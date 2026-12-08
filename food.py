"""Thin client for the Spoonacular API (https://spoonacular.com/food-api).

All requests are authenticated with the ``FW_API_KEY`` environment variable.
The key is checked when a request is made rather than at import time, so the
app (and its tests) can start without it.
"""

import os
from typing import Any

import requests

BASE_URL = "https://api.spoonacular.com"
REQUEST_TIMEOUT = 10  # seconds; stops a slow API call from hanging a worker


class Food:
    """Wrapper around the Spoonacular endpoints used by the app."""

    def __init__(self) -> None:
        self.api_key = os.environ.get("FW_API_KEY")
        self.headers = {"Content-Type": "application/json"}
        # Default search options: Italian cuisine, 4 results per search.
        self.search_defaults: dict[str, Any] = {"cuisine": "italian", "number": 4}

    # -- helpers -----------------------------------------------------------

    def _params(self, **extra: Any) -> dict[str, Any]:
        """Return query parameters with the API key added."""
        if not self.api_key:
            raise RuntimeError(
                "FW_API_KEY is not set. Get a key at https://spoonacular.com/food-api/console "
                "and add it to your .env file."
            )
        return {"apiKey": self.api_key, **extra}

    def _request(self, method: str, path: str, **params: Any) -> Any:
        response = requests.request(
            method,
            f"{BASE_URL}{path}",
            headers=self.headers,
            params=self._params(**params),
            timeout=REQUEST_TIMEOUT,
        )
        return response.json()

    # -- endpoints ---------------------------------------------------------

    def get_recipe(self, recipe_name: str) -> Any:
        """Search recipes by name (``/recipes/complexSearch``)."""
        return self._request("GET", "/recipes/complexSearch", **self.search_defaults, query=recipe_name)

    def get_ingredient(self, recipe_id: int) -> Any:
        """Full recipe details: ingredients, instructions, summary (``/recipes/{id}/information``)."""
        return self._request("GET", f"/recipes/{recipe_id}/information", includeNutrition=False)

    def connect_user(self, name: str, email: str) -> Any:
        """Create a Spoonacular user; the response holds the ``username`` and ``hash`` the meal planner needs."""
        return self._request("POST", "/users/connect", username=name, email=email)

    def generate_meal_plan(
        self, username: str, the_hash: str, time: str, calories: str, diet: str, exclude: str
    ) -> Any:
        """Generate a meal plan for one day or a week (``/mealplanner/generate``).

        Empty ``calories`` / ``exclude`` strings (blank form fields) are left out.
        ``calories`` is sent as Spoonacular's ``targetCalories`` parameter.
        """
        params: dict[str, Any] = {
            "username": username,
            "hash": the_hash,
            "timeFrame": time,
            "diet": diet,
        }
        if calories != "":
            params["targetCalories"] = calories
        if exclude != "":
            params["exclude"] = exclude
        return self._request("GET", "/mealplanner/generate", **params)
