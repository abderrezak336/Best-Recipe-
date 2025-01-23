from sqlalchemy.orm import relationship
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, url_for
from flask import jsonify, render_template, request, redirect, flash
from food import Food
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, login_user, LoginManager, current_user, logout_user, login_required




app = Flask(__name__)
app.config['SECRET_KEY'] = '8BYkEfBA6O6donzWlSihBXox7C0sKR6l'


#Connect to Database
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///clients.db'
db = SQLAlchemy()
db.init_app(app)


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

class Plan(db.Model):
    __tablename__ = "plan"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    name = db.Column(db.String, nullable=True)
    diet_name = db.Column(db.String, nullable=True)
    plan_data = db.Column(db.Text, nullable=False)

    plan_back = relationship("User", back_populates='user_back')



with app.app_context():
    db.create_all()

login_manager = LoginManager()
login_manager.init_app(app)



@login_manager.user_loader
def load_user(user_id):
    return db.get_or_404(User, user_id)

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        query = request.form["search"]
        return render_template("recipe.html", all_recipe=food.get_recipe(query)["results"])
    return render_template("index.html")

@app.route('/ingredient/<int:recipe_id>', methods=["GET", "POST"])
def show_recipe(recipe_id):
    return render_template("ingredient.html", ingredient_info=food.get_ingredient(recipe_id))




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

            new_plan = Plan(plan_back=current_user, name=data["name"], diet_name=data["diet"], plan_data=str(generate_data))
            db.session.add(new_plan)
            db.session.commit()
            return render_template("show_plans.html", meal_plan_data=generate_data)


        return render_template("add_meal.html")


@app.route("/show_plans")
def show_plans():
    pass



if __name__ == "__main__":
    app.run(debug=True)