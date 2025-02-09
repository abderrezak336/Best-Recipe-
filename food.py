import os

import requests




class Food:
    def __init__(self):
        self.api_key = os.environ.get("FW_API_KEY")
        self.url = "https://api.spoonacular.com/recipes/complexSearch"
        self.headers = {"Content-Type": "application/json"}
        self.paramater = {
            "cuisine": "italian",
            "apiKey": self.api_key,
            "number": 4

        }

    def get_recipe(self, recipe_name):
        self.paramater["query"] = recipe_name
        response = requests.get(url=self.url, params=self.paramater, headers=self.headers)
        return response.json()

    def get_ingredient(self, recipe_id):
        paramters = {"apiKey": self.api_key,"includeNutrition": False}
        response = requests.get(url=f"https://api.spoonacular.com/recipes/{recipe_id}/information", headers=self.headers,params=paramters)
        return response.json()

    def connect_user(self, name, email):
        paramters = {"apiKey": self.api_key, "username": name, "email": email}
        response = requests.post(url=f"https://api.spoonacular.com/users/connect", headers=self.headers,params=paramters)
        return response.json()

    def generate_meal_plan(self, username, the_hash, time, calories, diet, exclude):
        paramters = {"apiKey": self.api_key, "username": username,
                     "hash": the_hash, "timeFrame": time,
                     "diet": diet}
        if calories != "":
            paramters["calories"] = calories
        elif exclude != "":
            paramters["exclude"] = exclude
        response = requests.get(url=f"https://api.spoonacular.com/mealplanner/generate", headers=self.headers, params=paramters)
        return response.json()

    def get_meal_plan(self, username, time, start_date, the_hash):
        paramters = {"apiKey": self.api_key
                     }
        response = requests.get(url=f"https://api.spoonacular.com/mealplanner/public-templates", headers=self.headers, params=paramters)
        return response.json()



