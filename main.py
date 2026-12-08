from sqlalchemy import insert, delete
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import random
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, url_for, abort
from flask import jsonify, render_template, request, redirect, flash
from food import Food
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, login_user, LoginManager, current_user, logout_user, login_required
import os
import random
import secrets
from urllib.parse import unquote




app = Flask(__name__)
# The secret key signs session cookies: keep it out of source control.
# Set the SECRET_KEY environment variable (like FW_API_KEY). Without it, a random
# key is generated, which works but logs everyone out each time the app restarts.
app.config['SECRET_KEY'] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
if not os.environ.get("SECRET_KEY"):
    app.logger.warning("SECRET_KEY is not set; using a temporary random key.")


#Connect to Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///clients.db'
db = SQLAlchemy()
db.init_app(app)


dish = ["Breakfast", "Lunch", "Dinner"]

plans_name = ["plan-photo.jpg", "plan-photo2.jpg", "plan-photo3.jpg"]

food = Food()


class User(UserMixin, db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(100))
    username = db.Column(db.String(50))
    hash_password = db.Column(db.String(100))
    app_password = db.Column(db.String(100))
    app_username = db.Column(db.String(50))

    user_back = relationship("Plan", back_populates='plan_back')
    user_back2 = relationship("Favorite", back_populates='favorite_back')
    user_back3 = relationship("Comment", back_populates="comment_back")

# Association table
recipe_plan = db.Table('recipe_plan',
    db.Column('plan_id', db.Integer, db.ForeignKey('plan.id', ondelete='CASCADE'), primary_key=True),
    db.Column('recipe_id', db.Integer, db.ForeignKey('recipe.id', ondelete='CASCADE'), primary_key=True)
)

class Plan(db.Model):
    __tablename__ = "plan"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    name = db.Column(db.String, nullable=True)
    diet_name = db.Column(db.String, nullable=True)

    plan_back = relationship("User", back_populates='user_back')
    plan_back2 = relationship("Recipe", secondary=recipe_plan, back_populates='recipe_back')


class Recipe(db.Model):
    __tablename__ = "recipe"
    id = db.Column(db.Integer, primary_key=True)
    recipe_id = db.Column(db.Integer, nullable=True)
    type = db.Column(db.String(20), nullable=True)
    image = db.Column(db.String(500))
    title = db.Column(db.String(200))

    recipe_back = relationship("Plan",secondary=recipe_plan, back_populates='plan_back2')
    recipe_back2 = relationship("Comment", back_populates="comment_back2")


class Favorite(db.Model):
    __tablename__ = "favorite"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    recipe_id = db.Column(db.Integer, nullable=False)
    image = db.Column(db.String(500))
    title = db.Column(db.String(200))


    favorite_back = relationship("User", back_populates='user_back2')


class Comment(db.Model):
    __tablename__ = "comment"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    user_comment = db.Column(db.Text, nullable=False)

    recipe_id = db.Column(db.Integer, db.ForeignKey("recipe.id"))

    comment_back = relationship('User', back_populates='user_back3')
    comment_back2 = relationship("Recipe", back_populates="recipe_back2")




with app.app_context():
    db.create_all()



login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to continue."



@login_manager.user_loader
def load_user(user_id):
    return db.get_or_404(User, user_id)

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        query = request.form["search"]
        return render_template("recipe.html", all_recipe=food.get_recipe(query).get("results", []), query=query)
    return render_template("index.html")

@app.route('/ingredient/<int:recipe_id>', methods=["GET", "POST"])
def show_recipe(recipe_id):
    comments = (
        db.session.query(User.username, Recipe.id.label("recipe_id"), Comment.user_comment, Comment.id, User.id)
        .join(Comment, User.id == Comment.user_id)  # Join User with Comment
        .join(Recipe, Comment.recipe_id == Recipe.id)  # Join Comment with Recipe
        .filter(Comment.recipe_id == get_table_recipe_id(recipe_id))  # Filter comments by recipe_id
        .all()
    )

    # Convert results into a list of dictionaries for easier handling
    comment_list = [
        {"username": username, "recipe_id": recipe_id, "comment": user_comment, "comment_id": comment_id, "user_id": user_id}
        for username, recipe_id, user_comment, comment_id, user_id in comments
    ]

    return render_template("ingredient.html",
                           ingredient_info=food.get_ingredient(recipe_id),
                           comments=comment_list)

def get_table_recipe_id(recipe_id):
    try:
        result = db.session.execute(db.select(Recipe).where(Recipe.recipe_id == recipe_id)).scalar()
        return int(result.id)
    except AttributeError:
        pass


def add_recipe_plan(plan_id, recipe_id):
    stmt = insert(recipe_plan).values(plan_id=plan_id, recipe_id=recipe_id)
    db.session.execute(stmt)
    db.session.commit()

@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = request.form
        # Check if user email is already present in the database.
        result = db.session.execute(db.select(User).where(User.email == data["email"]))
        user = result.scalar()
        if user:
            # User already exists
            flash("You've already signed up with that email, log in instead!")
            return redirect(url_for('login'))

        hash_and_salted_password = generate_password_hash(
            data["password"],
            method='pbkdf2:sha256',
            salt_length=8
        )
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
        # This line will authenticate the user with Flask-Login
        login_user(new_user)
        return redirect(url_for("home"))
    return render_template("register.html", current_user=current_user)


@app.route("/login", methods=["POST", "GET"])
def login():
    if request.method == "POST":
        data = request.form
        result = db.session.execute(db.select(User).where(User.email == data["email"]))
        user = result.scalar()
        if not user:
            flash("the email you've entered is incorrect")
            return redirect(url_for("login"))
        elif not check_password_hash(user.password, data["password"]):
            flash("the password you've entered is incorrect")
            return redirect(url_for("login"))
        else:
            login_user(user)
            return redirect(url_for("home"))


    return render_template("login.html", current_user=current_user)


@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("home"))


@app.route("/generate_meal", methods=["POST", "GET"])
def generate_meal():
    if not current_user.is_authenticated:
        return redirect(url_for("register"))
    else:
        if request.method == "POST":
            data = request.form
            result = db.get_or_404(User, current_user.id)
            generate_data = food.generate_meal_plan(result.app_username,
                                                    result.hash_password,
                                                    data["time"], data["calories"],
                                                    data['diet'], data["exclude"])

            new_plan = Plan(plan_back=current_user, name=data["name"], diet_name=data["diet"])
            db.session.add(new_plan)
            db.session.commit()
            if "week" in str(generate_data):
                for day_name, day in generate_data["week"].items():
                    for index, f in enumerate(day["meals"]):
                        recipe_data = food.get_ingredient(int(f["id"]))
                        new_recipe = Recipe(recipe_id=f["id"], type=dish[index], title=recipe_data["title"], image=recipe_data["image"])
                        db.session.add(new_recipe)
                        db.session.commit()
                        add_recipe_plan(new_plan.id, new_recipe.id)
            else:
                for index, f in enumerate(generate_data["meals"]):
                    recipe_data = food.get_ingredient(int(f["id"]))
                    new_recipe = Recipe(recipe_id=f["id"], type=dish[index], title=recipe_data["title"], image=recipe_data["image"])
                    db.session.add(new_recipe)
                    db.session.commit()
                    add_recipe_plan(new_plan.id, new_recipe.id)
            flash(f"Your meal plan \"{new_plan.name}\" is ready!", "success")
            return redirect(url_for("show_plan", plan_id=new_plan.id))


        return render_template("add_meal.html")


@app.route("/show_plans")
@login_required
def show_plans():
    user_plans = db.session.execute(db.select(Plan).where(Plan.user_id == current_user.id)).scalars().all()
    return render_template("show_plans.html", plans=user_plans, name=random.choice(plans_name))



@app.route("/show_plan/<int:plan_id>", methods=["GET", "POST"])
@login_required
def show_plan(plan_id):
    # Ensure the plan belongs to the current user
    result = (
        db.session.query(
            Plan.id,
            Plan.name,
            Plan.diet_name,
            Recipe.recipe_id,
            Recipe.type,
            Recipe.title,
            Recipe.image
        )
        .join(recipe_plan, Plan.id == recipe_plan.c.plan_id)  # Join plan and recipe_plan
        .join(Recipe, Recipe.id == recipe_plan.c.recipe_id)  # Join recipe_plan and recipe
        .filter(Plan.id == plan_id, Plan.user_id == current_user.id)  # Filter for the specific plan_id and user_id
        .all()
    )

    # If no result is found, the plan either doesn't exist or doesn't belong to the user
    if not result:
        abort(404)  # Return a 404 error if the plan is not found or doesn't belong to the user

    # Process the result if needed
    all_plans = [result[i:i + 3] for i in range(0, len(result), 3)]

    return render_template("show_plan.html", plan=all_plans)


@app.route("/delete_plan/<int:plan_id>")
@login_required
def delete_plan(plan_id):
    # Fetch the plan to delete; only its owner may delete it
    plan_to_delete = db.get_or_404(Plan, plan_id)
    if plan_to_delete.user_id != current_user.id:
        abort(403)

    # Step 1: Delete associated records from the recipe_plan table
    db.session.execute(recipe_plan.delete().where(recipe_plan.c.plan_id == plan_id))

    # Step 2: Delete associated recipes from the Recipe table
    subquery = db.session.query(recipe_plan.c.recipe_id).filter(recipe_plan.c.plan_id == plan_id).subquery()
    delete_query = delete(Recipe).where(Recipe.id.in_(subquery))
    db.session.execute(delete_query)

    # Step 3: Delete the plan
    db.session.delete(plan_to_delete)

    # Commit the changes
    db.session.commit()

    flash(f"\"{plan_to_delete.name}\" was deleted.", "success")
    return redirect(url_for("show_plans"))


@app.route("/delete_comment/<int:comment_id>/<int:user_id>/<int:recipe_id>", methods=["GET", "POST"])
@login_required
def delete_comment(comment_id, user_id, recipe_id):
    comment_to_delete = db.get_or_404(Comment, comment_id)
    # Only the author may delete a comment (the user_id in the URL is not trusted)
    if comment_to_delete.user_id != current_user.id:
        abort(403)
    db.session.delete(comment_to_delete)
    db.session.commit()
    return redirect(url_for("show_recipe", recipe_id=recipe_id))


@app.route("/add_to_favorite/<int:recipe_id>/<string:title>/<path:image>", methods=["POST", "GET"])
@login_required
def add_to_favorite(recipe_id, title, image):
    image = unquote(image)  # Decode URL parameter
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
        # Only remove the recipe from the current user's favorites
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

@app.route("/add_comment/<int:recipe_id>", methods=["POST", "GET"])
@login_required
def add_comment(recipe_id):
    requested_recipe = db.session.execute(db.select(Recipe).where(Recipe.recipe_id == recipe_id)).scalars().first()
    if request.method == "POST":
        data = request.form
        new_comment = Comment(user_comment=data["comment"], comment_back=current_user, comment_back2=requested_recipe)
        db.session.add(new_comment)
        db.session.commit()
        return redirect(url_for("show_recipe", recipe_id=recipe_id))





if __name__ == "__main__":
    app.run(debug=True)