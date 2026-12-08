"""Best Recipe: a Flask web app for finding recipes and planning meals.

Users search recipes through the Spoonacular API, generate daily or weekly meal
plans, save favorites and comment on recipes. Accounts, plans, favorites and
comments are stored in a local SQLite database through Flask-SQLAlchemy.

Run locally with ``python main.py`` (see README.md for setup).
"""

import os
import secrets
from urllib.parse import unquote

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import delete, insert
from sqlalchemy.orm import relationship
from werkzeug.security import check_password_hash, generate_password_hash

from food import Food

load_dotenv()  # read a local .env file in development; real env vars take precedence

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

app = Flask(__name__)
# The secret key signs session cookies: keep it out of source control.
# Without SECRET_KEY a random key is generated. That works, but everyone is
# logged out whenever the app restarts.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
if not os.environ.get("SECRET_KEY"):
    app.logger.warning("SECRET_KEY is not set; using a temporary random key.")

# Relative SQLite paths resolve to the instance/ folder (instance/clients.db).
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///clients.db")
db = SQLAlchemy()
db.init_app(app)

# Spoonacular returns the meals of each day in this order.
dish = ["Breakfast", "Lunch", "Dinner"]

food = Food()


# --------------------------------------------------------------------------
# Models
# --------------------------------------------------------------------------
# The relationship attribute names (user_back, plan_back2, ...) are used across
# the codebase and kept as-is; each one's docstring says what it points to.


class User(UserMixin, db.Model):  # type: ignore[name-defined]
    """An account. ``app_username``/``hash_password`` are the Spoonacular
    credentials from ``/users/connect``, needed to generate meal plans."""

    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(100))  # werkzeug password hash
    username = db.Column(db.String(50))
    hash_password = db.Column(db.String(100))  # Spoonacular user hash
    app_password = db.Column(db.String(100))  # Spoonacular password
    app_username = db.Column(db.String(50))  # Spoonacular username

    user_back = relationship("Plan", back_populates="plan_back")  # the user's plans
    user_back2 = relationship("Favorite", back_populates="favorite_back")  # the user's favorites
    user_back3 = relationship("Comment", back_populates="comment_back")  # the user's comments


# Many-to-many: which recipes belong to which plan.
recipe_plan = db.Table(
    "recipe_plan",
    db.Column("plan_id", db.Integer, db.ForeignKey("plan.id", ondelete="CASCADE"), primary_key=True),
    db.Column("recipe_id", db.Integer, db.ForeignKey("recipe.id", ondelete="CASCADE"), primary_key=True),
)


class Plan(db.Model):  # type: ignore[name-defined]
    """A named meal plan owned by a user."""

    __tablename__ = "plan"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    name = db.Column(db.String, nullable=True)
    diet_name = db.Column(db.String, nullable=True)

    plan_back = relationship("User", back_populates="user_back")  # owner
    plan_back2 = relationship("Recipe", secondary=recipe_plan, back_populates="recipe_back")  # recipes


class Recipe(db.Model):  # type: ignore[name-defined]
    """A meal inside a plan. ``recipe_id`` is the Spoonacular id; ``id`` is local."""

    __tablename__ = "recipe"
    id = db.Column(db.Integer, primary_key=True)
    recipe_id = db.Column(db.Integer, nullable=True)
    type = db.Column(db.String(20), nullable=True)  # Breakfast / Lunch / Dinner
    image = db.Column(db.String(500))
    title = db.Column(db.String(200))

    recipe_back = relationship("Plan", secondary=recipe_plan, back_populates="plan_back2")  # plans
    recipe_back2 = relationship("Comment", back_populates="comment_back2")  # comments


class Favorite(db.Model):  # type: ignore[name-defined]
    """A Spoonacular recipe a user saved to favorites."""

    __tablename__ = "favorite"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    recipe_id = db.Column(db.Integer, nullable=False)  # Spoonacular id
    image = db.Column(db.String(500))
    title = db.Column(db.String(200))

    favorite_back = relationship("User", back_populates="user_back2")  # owner


class Comment(db.Model):  # type: ignore[name-defined]
    """A user's comment on a recipe (linked to a local ``Recipe`` row)."""

    __tablename__ = "comment"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    user_comment = db.Column(db.Text, nullable=False)

    recipe_id = db.Column(db.Integer, db.ForeignKey("recipe.id"))

    comment_back = relationship("User", back_populates="user_back3")  # author
    comment_back2 = relationship("Recipe", back_populates="recipe_back2")  # recipe


with app.app_context():
    db.create_all()


# --------------------------------------------------------------------------
# Authentication
# --------------------------------------------------------------------------

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"  # type: ignore[assignment]
login_manager.login_message = "Please log in to continue."


@login_manager.user_loader
def load_user(user_id):
    # Returning None (rather than 404) lets a stale session for a deleted user
    # fall back to "logged out".
    return db.session.get(User, int(user_id))


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def get_table_recipe_id(recipe_id):
    """Map a Spoonacular recipe id to the local ``Recipe.id`` (None if absent)."""
    result = db.session.execute(db.select(Recipe).where(Recipe.recipe_id == recipe_id)).scalar()
    return result.id if result else None


def add_recipe_plan(plan_id, recipe_id):
    """Link a local recipe to a plan."""
    db.session.execute(insert(recipe_plan).values(plan_id=plan_id, recipe_id=recipe_id))
    db.session.commit()


# --------------------------------------------------------------------------
# Routes: recipes
# --------------------------------------------------------------------------


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        query = request.form["search"]
        return render_template("recipe.html", all_recipe=food.get_recipe(query).get("results", []), query=query)
    return render_template("index.html")


@app.route("/ingredient/<int:recipe_id>", methods=["GET", "POST"])
def show_recipe(recipe_id):
    comments = (
        db.session.query(User.username, Recipe.id.label("recipe_id"), Comment.user_comment, Comment.id, User.id)
        .join(Comment, User.id == Comment.user_id)
        .join(Recipe, Comment.recipe_id == Recipe.id)
        .filter(Comment.recipe_id == get_table_recipe_id(recipe_id))
        .all()
    )
    comment_list = [
        {
            "username": username,
            "recipe_id": local_recipe_id,
            "comment": user_comment,
            "comment_id": comment_id,
            "user_id": user_id,
        }
        for username, local_recipe_id, user_comment, comment_id, user_id in comments
    ]
    return render_template("ingredient.html", ingredient_info=food.get_ingredient(recipe_id), comments=comment_list)


# --------------------------------------------------------------------------
# Routes: accounts
# --------------------------------------------------------------------------


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = request.form
        user = db.session.execute(db.select(User).where(User.email == data["email"])).scalar()
        if user:
            flash("You've already signed up with that email, log in instead!")
            return redirect(url_for("login"))

        hash_and_salted_password = generate_password_hash(data["password"], method="pbkdf2:sha256", salt_length=8)
        # Every account gets a Spoonacular user so it can generate meal plans.
        user_info = food.connect_user(data["username"], data["email"])
        new_user = User(
            email=data["email"],
            username=data["username"],
            hash_password=user_info["hash"],
            app_password=user_info["spoonacularPassword"],
            app_username=user_info["username"],
            password=hash_and_salted_password,
        )
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for("home"))
    return render_template("register.html", current_user=current_user)


@app.route("/login", methods=["POST", "GET"])
def login():
    if request.method == "POST":
        data = request.form
        user = db.session.execute(db.select(User).where(User.email == data["email"])).scalar()
        if not user:
            flash("the email you've entered is incorrect")
            return redirect(url_for("login"))
        if not check_password_hash(user.password, data["password"]):
            flash("the password you've entered is incorrect")
            return redirect(url_for("login"))
        login_user(user)
        return redirect(url_for("home"))
    return render_template("login.html", current_user=current_user)


@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("home"))


# --------------------------------------------------------------------------
# Routes: meal plans
# --------------------------------------------------------------------------


@app.route("/generate_meal", methods=["POST", "GET"])
def generate_meal():
    if not current_user.is_authenticated:
        return redirect(url_for("register"))

    if request.method == "POST":
        data = request.form
        user = db.get_or_404(User, current_user.id)
        generate_data = food.generate_meal_plan(
            user.app_username,
            user.hash_password,
            data["time"],
            data["calories"],
            data["diet"],
            data["exclude"],
        )

        new_plan = Plan(plan_back=current_user, name=data["name"], diet_name=data["diet"])
        db.session.add(new_plan)
        db.session.commit()

        # A weekly plan is {"week": {day: {"meals": [...]}}}; a daily plan is {"meals": [...]}.
        if "week" in generate_data:
            days = [day["meals"] for day in generate_data["week"].values()]
        else:
            days = [generate_data["meals"]]

        for meals in days:
            for index, meal in enumerate(meals):
                recipe_data = food.get_ingredient(int(meal["id"]))
                new_recipe = Recipe(
                    recipe_id=meal["id"],
                    type=dish[index],
                    title=recipe_data["title"],
                    image=recipe_data["image"],
                )
                db.session.add(new_recipe)
                db.session.commit()
                add_recipe_plan(new_plan.id, new_recipe.id)

        flash(f'Your meal plan "{new_plan.name}" is ready!', "success")
        return redirect(url_for("show_plan", plan_id=new_plan.id))

    return render_template("add_meal.html")


@app.route("/show_plans")
@login_required
def show_plans():
    user_plans = db.session.execute(db.select(Plan).where(Plan.user_id == current_user.id)).scalars().all()
    return render_template("show_plans.html", plans=user_plans)


@app.route("/show_plan/<int:plan_id>", methods=["GET", "POST"])
@login_required
def show_plan(plan_id):
    result = (
        db.session.query(Plan.id, Plan.name, Plan.diet_name, Recipe.recipe_id, Recipe.type, Recipe.title, Recipe.image)
        .join(recipe_plan, Plan.id == recipe_plan.c.plan_id)
        .join(Recipe, Recipe.id == recipe_plan.c.recipe_id)
        # Filtering on user_id means other users' plans return 404, not data.
        .filter(Plan.id == plan_id, Plan.user_id == current_user.id)
        .all()
    )
    if not result:
        abort(404)

    # Group the meals into days of 3 (breakfast, lunch, dinner).
    all_plans = [result[i : i + 3] for i in range(0, len(result), 3)]
    return render_template("show_plan.html", plan=all_plans)


@app.route("/delete_plan/<int:plan_id>")
@login_required
def delete_plan(plan_id):
    plan_to_delete = db.get_or_404(Plan, plan_id)
    if plan_to_delete.user_id != current_user.id:
        abort(403)

    # NOTE: the association rows are deleted before the subquery below reads
    # them, so the plan's Recipe rows are never actually removed. See README
    # "Roadmap": fixing it needs a decision about comments on those recipes.
    db.session.execute(recipe_plan.delete().where(recipe_plan.c.plan_id == plan_id))
    plan_recipe_ids = db.select(recipe_plan.c.recipe_id).where(recipe_plan.c.plan_id == plan_id)
    db.session.execute(delete(Recipe).where(Recipe.id.in_(plan_recipe_ids)))
    db.session.delete(plan_to_delete)
    db.session.commit()

    flash(f'"{plan_to_delete.name}" was deleted.', "success")
    return redirect(url_for("show_plans"))


# --------------------------------------------------------------------------
# Routes: favorites
# --------------------------------------------------------------------------


@app.route("/add_to_favorite/<int:recipe_id>/<string:title>/<path:image>", methods=["POST", "GET"])
@login_required
def add_to_favorite(recipe_id, title, image):
    image = unquote(image)  # the template URL-encodes the image URL
    new_favorite = Favorite(user_id=current_user.id, recipe_id=recipe_id, image=image, title=title)
    db.session.add(new_favorite)
    db.session.commit()
    return redirect(url_for("show_favorite"))


@app.route("/show_favorite")
@login_required
def show_favorite():
    result = db.session.execute(db.select(Favorite).where(Favorite.user_id == current_user.id)).scalars().all()
    return render_template("add_to_favorite.html", user_favorites=result)


@app.route("/delete_favorite_recipe/<int:recipe_id>")
@login_required
def delete_favorite_recipe(recipe_id):
    try:
        db.session.execute(
            Favorite.__table__.delete().where(
                Favorite.recipe_id == recipe_id,
                Favorite.user_id == current_user.id,
            )
        )
        db.session.commit()
        flash("Recipe removed from your favorites.", "success")
    except Exception as e:
        db.session.rollback()
        app.logger.exception("Could not delete favorite %s: %s", recipe_id, e)
        flash("Something went wrong while removing that recipe. Please try again.", "danger")
    return redirect(url_for("show_favorite"))


# --------------------------------------------------------------------------
# Routes: comments
# --------------------------------------------------------------------------


@app.route("/add_comment/<int:recipe_id>", methods=["POST", "GET"])
@login_required
def add_comment(recipe_id):
    if request.method == "POST":
        requested_recipe = db.session.execute(db.select(Recipe).where(Recipe.recipe_id == recipe_id)).scalars().first()
        new_comment = Comment(
            user_comment=request.form["comment"], comment_back=current_user, comment_back2=requested_recipe
        )
        db.session.add(new_comment)
        db.session.commit()
    return redirect(url_for("show_recipe", recipe_id=recipe_id))


@app.route("/delete_comment/<int:comment_id>/<int:user_id>/<int:recipe_id>", methods=["GET", "POST"])
@login_required
def delete_comment(comment_id, user_id, recipe_id):
    comment_to_delete = db.get_or_404(Comment, comment_id)
    # Only the author may delete a comment (the user_id in the URL is not trusted).
    if comment_to_delete.user_id != current_user.id:
        abort(403)
    db.session.delete(comment_to_delete)
    db.session.commit()
    return redirect(url_for("show_recipe", recipe_id=recipe_id))


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1")
