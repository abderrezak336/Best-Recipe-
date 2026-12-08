# Best Recipe 🍝

**Search recipes, generate diet-aware meal plans and keep your favorites, all in one Flask app powered by the Spoonacular API.**

[![CI](https://github.com/abderrezak336/Food-Meal-Planning-Abi-Based-Website/actions/workflows/ci.yml/badge.svg)](https://github.com/abderrezak336/Food-Meal-Planning-Abi-Based-Website/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/flask-3.1-000000?logo=flask)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## Overview

Best Recipe turns the [Spoonacular Food API](https://spoonacular.com/food-api) into a small, personal cooking companion. Visitors can search recipes and read full ingredient lists and instructions. Registered users can also generate breakfast/lunch/dinner plans for a day or a week, save favorite recipes and comment on dishes.

### Key features

- 🔎 **Recipe search**: search Italian recipes by name, with 4 results per query.
- 📋 **Recipe details**: ingredients (metric and US units), instructions, timings, servings and diet badges.
- 🗓️ **Meal planner**: one-day or one-week plans with 11 diets (Vegan, Ketogenic, Paleo, Whole30…), an optional calorie target and excluded ingredients.
- ❤️ **Favorites**: save recipes to a personal list and remove them later.
- 💬 **Comments**: discuss the recipes in your plans; only the author can delete a comment.
- 🔐 **Accounts**: registration and login with hashed passwords (Flask-Login). Plans and favorites are private to their owner.

## Architecture

```mermaid
flowchart LR
    B[Browser] -->|HTTP| R[Flask routes<br/>main.py]
    R --> T[Jinja templates<br/>templates/]
    R --> L[Flask-Login<br/>sessions]
    R --> M[SQLAlchemy models<br/>main.py]
    M --> D[(SQLite<br/>instance/clients.db)]
    R --> F[Food client<br/>food.py]
    F -->|HTTPS + apiKey| S[Spoonacular API]
```

| Module | Responsibility |
|---|---|
| `main.py` | App configuration, SQLAlchemy models (`User`, `Plan`, `Recipe`, `Favorite`, `Comment`), auth setup and every route |
| `food.py` | `Food`, a Spoonacular client: recipe search, recipe information, user connect, meal plan generation (10 s timeout) |
| `templates/` | Jinja2 pages extending `base.html`; shared components live in `_macros.html` |
| `static/` | Stylesheet (`css/main.css`) and images (`assets/`) |
| `tests/` | pytest smoke suite with a stubbed Spoonacular client and an in-memory database |

### Request flow: generating a meal plan

1. A logged-in user submits the form on `/generate_meal` (name, day/week, diet, calories, exclusions).
2. `generate_meal()` calls `Food.generate_meal_plan()` with the user's Spoonacular username and hash, which were stored when the user registered through `/users/connect`.
3. The app creates a `Plan` row. For every meal returned, it fetches the recipe's title and image (`/recipes/{id}/information`), stores a `Recipe` row labelled Breakfast, Lunch or Dinner, and links it through the `recipe_plan` table.
4. The user is redirected to `/show_plan/<id>`. That query filters on the current user's id, so other users get a 404.

## Tech stack

| Category | Technology |
|---|---|
| Language | Python 3.10+ |
| Web framework | Flask 3.1, Jinja2 |
| Auth | Flask-Login, Werkzeug password hashing |
| Database | SQLite through Flask-SQLAlchemy 3.1 / SQLAlchemy 2.0 |
| External API | Spoonacular Food API (`requests`) |
| Frontend | Bootstrap 5, Bootstrap Icons |
| Tooling | Ruff (lint and format), mypy, pytest, GitHub Actions |

## Getting started

### Prerequisites

- Python **3.10 or newer** ([download](https://www.python.org/downloads/))
- A free **Spoonacular API key**: sign up at [spoonacular.com/food-api/console](https://spoonacular.com/food-api/console#Dashboard)

### Install

```bash
git clone https://github.com/abderrezak336/Food-Meal-Planning-Abi-Based-Website.git
cd Food-Meal-Planning-Abi-Based-Website
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### Configure

```bash
cp .env.example .env   # Windows: copy .env.example .env
```

| Variable | Required | Default | Description |
|---|---|---|---|
| `FW_API_KEY` | ✅ | none | Spoonacular API key, used by every search, recipe, registration and meal-plan request |
| `SECRET_KEY` | recommended | random per start | Signs session cookies. Generate one: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | no | `sqlite:///clients.db` | SQLAlchemy URL; relative SQLite files live in `instance/` |
| `FLASK_DEBUG` | no | `0` | `1` enables the debugger and auto-reload (development only) |

### Run

```bash
python main.py
```

Open <http://127.0.0.1:5000>. The database tables are created automatically on first start.

## Usage

1. **Search:** type a dish (for example *risotto*) on the home page and open a result for its full recipe.
2. **Sign up:** registration also creates your Spoonacular planner account behind the scenes.
3. **Plan:** under **Meal Planner**, choose a name, *day* or *week*, a diet and optional calories or exclusions. You're taken straight to the new plan.
4. **Save and discuss:** use the ❤️ on a recipe to add it to **Favorites**, and comment on recipes from your plans.

### Routes

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET, POST | `/` | none | Landing page; POST `search` shows the results |
| GET | `/ingredient/<recipe_id>` | none | Recipe details and comments |
| GET, POST | `/register`, `/login` | none | Create an account / sign in |
| GET | `/logout` | none | Sign out |
| GET, POST | `/generate_meal` | user | Meal-plan form; POST generates a plan |
| GET | `/show_plans`, `/show_plan/<plan_id>` | user | List plans / view one plan |
| GET | `/delete_plan/<plan_id>` | owner | Delete a plan |
| POST | `/add_to_favorite/<recipe_id>/<title>/<image>` | user | Save a favorite |
| GET | `/show_favorite` | user | List favorites |
| GET | `/delete_favorite_recipe/<recipe_id>` | user | Remove a favorite |
| POST | `/add_comment/<recipe_id>` | user | Add a comment (`comment` form field) |
| GET | `/delete_comment/<comment_id>/<user_id>/<recipe_id>` | author | Delete a comment |

### Development checks

```bash
pip install -r requirements-dev.txt
ruff check .            # lint
ruff format --check .   # formatting
mypy .                  # types
pytest                  # tests (no network or API key needed)
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full workflow.

## Project structure

```text
.
├── main.py                 # Flask app: config, models, auth, routes
├── food.py                 # Spoonacular API client
├── templates/              # Jinja2 pages (base.html layout + _macros.html components)
├── static/
│   ├── css/main.css        # Site styles
│   └── assets/             # Logo, illustrations, plan cover photos
├── tests/                  # pytest suite (stubbed API, in-memory DB)
├── .github/                # CI workflow, issue and PR templates
├── .env.example            # Documented environment variables
├── pyproject.toml          # Ruff, mypy and pytest configuration
├── requirements.txt        # Runtime dependencies
└── requirements-dev.txt    # Runtime + dev tooling
```

## Roadmap

- [ ] **CSRF protection** (Flask-WTF `CSRFProtect`), and moving delete actions from GET links to POST forms.
- [ ] **Plan deletion cleanup:** the plan's `Recipe` rows are currently left behind. Delete them, with a deliberate policy for comments attached to them.
- [ ] **Comments on any recipe:** comments are tied to recipes stored in a plan, so recipes outside your plans can't keep comments yet.
- [ ] **Sanitize Spoonacular HTML** (summary and instructions) with an allow-list sanitizer such as `nh3` instead of `| safe`.
- [ ] **Graceful API errors:** a friendly message instead of a 500 when Spoonacular is down, the quota is exhausted or registration fails.
- [ ] **Favorites:** prevent duplicates, and look up title and image server-side instead of trusting the URL.
- [ ] **App factory and blueprints** (`create_app()`), plus Alembic migrations through Flask-Migrate.
- [ ] Configurable search cuisine and result count.

## License

Released under the [MIT License](LICENSE).

Recipe data and images are provided by the [Spoonacular API](https://spoonacular.com/food-api). Use of the API is subject to [Spoonacular's terms](https://spoonacular.com/food-api/terms), including attribution requirements.
