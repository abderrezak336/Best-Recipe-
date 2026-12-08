"""Tests for the Spoonacular client (HTTP is stubbed)."""

import pytest

import food


class FakeResponse:
    def json(self):
        return {"ok": True}


@pytest.fixture
def captured(monkeypatch):
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append({"method": method, "url": url, **kwargs})
        return FakeResponse()

    monkeypatch.setattr(food.requests, "request", fake_request)
    monkeypatch.setenv("FW_API_KEY", "abc")
    return calls


def test_search_sends_key_query_and_timeout(captured):
    food.Food().get_recipe("pizza")
    call = captured[0]
    assert call["url"].endswith("/recipes/complexSearch")
    assert call["params"]["apiKey"] == "abc"
    assert call["params"]["query"] == "pizza"
    assert call["timeout"] == food.REQUEST_TIMEOUT


def test_searches_do_not_leak_state_between_calls(captured):
    client = food.Food()
    client.get_recipe("pizza")
    client.get_recipe("soup")
    assert [c["params"]["query"] for c in captured] == ["pizza", "soup"]
    assert "query" not in client.search_defaults


def test_meal_plan_sends_calories_and_exclusions_together(captured):
    food.Food().generate_meal_plan("u", "h", "day", "2000", "vegan", "nuts")
    params = captured[0]["params"]
    assert params["targetCalories"] == "2000"
    assert params["exclude"] == "nuts"


def test_meal_plan_omits_blank_fields(captured):
    food.Food().generate_meal_plan("u", "h", "week", "", "vegan", "")
    params = captured[0]["params"]
    assert "targetCalories" not in params
    assert "exclude" not in params


def test_missing_api_key_fails_clearly(monkeypatch):
    monkeypatch.delenv("FW_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="FW_API_KEY"):
        food.Food().get_ingredient(1)
