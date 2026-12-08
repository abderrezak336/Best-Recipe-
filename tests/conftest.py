"""Shared fixtures.

main.py configures itself at import time, so the environment variables below
must be set *before* it is imported. Spoonacular is stubbed: the tests need
no network access and no real API key.
"""

import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["FW_API_KEY"] = "test-key"

import pytest  # noqa: E402

import main  # noqa: E402


def fake_recipe(recipe_id: int) -> dict:
    return {
        "id": recipe_id,
        "title": f"Recipe {recipe_id}",
        "image": f"https://img.example/{recipe_id}.jpg",
        "readyInMinutes": 30,
        "servings": 2,
        "summary": "A tasty dish.",
        "instructions": "Cook it.",
        "extendedIngredients": [
            {
                "name": "pasta",
                "measures": {
                    "metric": {"amount": 200, "unitShort": "g"},
                    "us": {"amount": 7.05, "unitShort": "oz"},
                },
            }
        ],
    }


class FakeFood:
    """Stand-in for food.Food that returns canned Spoonacular responses."""

    def __init__(self) -> None:
        self.meal_plan_calls: list[tuple] = []

    def get_recipe(self, recipe_name):
        return {"results": [{"id": 1, "title": f"{recipe_name} classic", "image": "https://img.example/1.jpg"}]}

    def get_ingredient(self, recipe_id):
        return fake_recipe(recipe_id)

    def connect_user(self, name, email):
        return {"username": f"sp-{name}", "spoonacularPassword": "pw", "hash": "h4sh"}

    def generate_meal_plan(self, username, the_hash, time, calories, diet, exclude):
        self.meal_plan_calls.append((username, the_hash, time, calories, diet, exclude))
        meals = [{"id": 101}, {"id": 102}, {"id": 103}]
        if time == "week":
            return {"week": {"monday": {"meals": meals}, "tuesday": {"meals": meals}}}
        return {"meals": meals}


@pytest.fixture
def fake_food(monkeypatch):
    stub = FakeFood()
    monkeypatch.setattr(main, "food", stub)
    return stub


@pytest.fixture
def client(fake_food):
    main.app.config.update(TESTING=True)
    with main.app.app_context():
        main.db.drop_all()
        main.db.create_all()
    with main.app.test_client() as test_client:
        yield test_client


def register(client, username="alice", email="alice@example.com", password="password123"):
    return client.post("/register", data={"username": username, "email": email, "password": password})


def login(client, email="alice@example.com", password="password123"):
    return client.post("/login", data={"email": email, "password": password})


def create_plan(client, time="day", name="My plan"):
    return client.post(
        "/generate_meal",
        data={"name": name, "time": time, "diet": "vegetarian", "calories": "", "exclude": ""},
    )
