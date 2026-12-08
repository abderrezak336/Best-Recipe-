# Contributing

Thanks for helping improve Best Recipe! This guide covers local setup and the checks every change must pass.

## Development setup

```bash
git clone https://github.com/abderrezak336/Food-Meal-Planning-Abi-Based-Website.git
cd Food-Meal-Planning-Abi-Based-Website
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # then add your Spoonacular key
python main.py
```

## Checks (the same ones CI runs)

```bash
ruff check .            # lint (add --fix to autofix)
ruff format --check .   # formatting (run `ruff format .` to fix)
mypy .                  # type-check
pytest                  # tests: no network or real API key needed
```

Tests stub the Spoonacular API (`tests/conftest.py`) and use an in-memory SQLite database. New features should come with a test in `tests/`.

## Branches and commits

- Branch from `main`: `feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>`.
- Write commit messages in the imperative mood, with a short summary line: `Add favorites pagination`, `Fix meal plan exclusions`.
- Keep pull requests focused, and fill in the PR template.

## Secrets

Never commit `.env`, API keys or `instance/*.db`. Configuration goes through environment variables; document any new variable in `.env.example` and the README.

## Reporting security issues

Please **don't** open a public issue for a vulnerability. Report it privately through GitHub's [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) on this repository, or contact the maintainer through their GitHub profile.
