"""Smoke tests for the main user flows."""

import main
from tests.conftest import create_plan, login, register


def test_home_page_renders(client):
    assert client.get("/").status_code == 200


def test_search_shows_results(client):
    response = client.post("/", data={"search": "pasta"})
    assert response.status_code == 200
    assert b"pasta classic" in response.data


def test_recipe_page_renders(client):
    response = client.get("/ingredient/42")
    assert response.status_code == 200
    assert b"Recipe 42" in response.data


def test_register_creates_and_logs_in_user(client):
    response = register(client)
    assert response.status_code == 302
    with main.app.app_context():
        user = main.db.session.execute(main.db.select(main.User)).scalar_one()
        assert user.app_username == "sp-alice"
        assert user.password != "password123"  # stored hashed
    assert client.get("/show_plans").status_code == 200


def test_duplicate_registration_redirects_to_login(client):
    register(client)
    client.get("/logout")
    response = register(client)
    assert response.headers["Location"].endswith("/login")


def test_login_rejects_wrong_password(client):
    register(client)
    client.get("/logout")
    response = login(
        client,
        password="wrong",
    )
    assert response.headers["Location"].endswith("/login")
    assert client.get("/show_plans").status_code == 302


def test_login_and_logout(client):
    register(client)
    client.get("/logout")
    assert login(client).headers["Location"].endswith("/")
    assert client.get("/show_favorite").status_code == 200


def test_protected_pages_require_login(client):
    for url in ["/show_plans", "/show_favorite", "/show_plan/1", "/delete_plan/1"]:
        response = client.get(url)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_generate_meal_redirects_anonymous_users_to_register(client):
    assert client.get("/generate_meal").headers["Location"].endswith("/register")


def test_generate_daily_plan_and_view_it(client, fake_food):
    register(client)
    response = create_plan(client)
    assert response.status_code == 302
    assert fake_food.meal_plan_calls[0][:3] == ("sp-alice", "h4sh", "day")

    page = client.get(response.headers["Location"])
    assert page.status_code == 200
    assert b"Recipe 101" in page.data
    assert b"My plan" in client.get("/show_plans").data


def test_generate_weekly_plan(client):
    register(client)
    create_plan(client, time="week")
    with main.app.app_context():
        plan = main.db.session.execute(main.db.select(main.Plan)).scalar_one()
        assert len(plan.plan_back2) == 6  # 2 days x 3 meals


def test_users_cannot_see_or_delete_other_users_plans(client):
    register(client)
    create_plan(client)
    client.get("/logout")
    register(client, username="bob", email="bob@example.com")
    assert client.get("/show_plan/1").status_code == 404
    assert client.get("/delete_plan/1").status_code == 403


def test_delete_own_plan(client):
    register(client)
    create_plan(client)
    assert client.get("/delete_plan/1").status_code == 302
    with main.app.app_context():
        assert main.db.session.get(main.Plan, 1) is None


def test_favorites_add_and_remove(client):
    register(client)
    client.post("/add_to_favorite/7/Lasagna/https%3A%2F%2Fimg.example%2F7.jpg")
    page = client.get("/show_favorite")
    assert b"Lasagna" in page.data
    assert b"https://img.example/7.jpg" in page.data

    client.get("/delete_favorite_recipe/7")
    assert b"Lasagna" not in client.get("/show_favorite").data


def test_comment_add_and_delete(client):
    register(client)
    create_plan(client)  # comments attach to recipes stored in a plan
    client.post("/add_comment/101", data={"comment": "Delicious!"})
    assert b"Delicious!" in client.get("/ingredient/101").data

    with main.app.app_context():
        comment = main.db.session.execute(main.db.select(main.Comment)).scalar_one()
        comment_id, user_id = comment.id, comment.user_id
    client.get(f"/delete_comment/{comment_id}/{user_id}/101")
    assert b"Delicious!" not in client.get("/ingredient/101").data


def test_comment_get_redirects_instead_of_erroring(client):
    register(client)
    response = client.get("/add_comment/101")
    assert response.status_code == 302


def test_users_cannot_delete_other_users_comments(client):
    register(client)
    create_plan(client)
    client.post("/add_comment/101", data={"comment": "Mine"})
    client.get("/logout")
    register(client, username="bob", email="bob@example.com")
    assert client.get("/delete_comment/1/2/101").status_code == 403


def test_stale_session_for_deleted_user_is_logged_out(client):
    register(client)
    with main.app.app_context():
        main.db.session.execute(main.db.delete(main.User))
        main.db.session.commit()
    assert client.get("/").status_code == 200
