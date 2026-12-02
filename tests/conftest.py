"""Shared fixtures. All data here is made up; never use a real instance or account."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse

from custom_components.recipesage.const import CONF_USER_ID, DOMAIN

pytest_plugins = ["pytest_homeassistant_custom_component"]

HOST = "recipes.example.com"
URL = f"https://{HOST}"
API = f"{URL}/api"
USER_ID = "00000000-0000-4000-8000-000000000001"
OTHER_USER_ID = "00000000-0000-4000-8000-000000000002"
EMAIL = "cook@example.com"
PASSWORD = "correct horse battery staple"
TOKEN = "a1" * 48  # 96 hex characters, like a real session token
NEW_TOKEN = "b2" * 48
NAME = "Test Cook"

SPEC_PATHS = [
    "/compat/v2/users/login",
    "/compat/v2/users/logout",
    "/compat/v2/users/validateSession",
    "/compat/v2/users/getMe",
    "/compat/v2/shoppingLists/getShoppingLists",
    "/compat/v2/mealPlans/getMealPlans",
    "/compat/v2/recipes/getRecipes",
    "/compat/v2/recipes/getRecipe",
    "/compat/v2/recipes/searchRecipes",
    "/compat/v2/labels/getLabels",
    "/compat/v2/users/getMyFriends",
]

# A small made-up recipe book. Two recipes share a title on purpose.
FRIEND_ID = "00000000-0000-4000-8000-0000000000f1"
FRIEND_NAME = "Sam"
RECIPE_IDS = {
    "soup": "00000000-0000-4000-8000-0000000000a1",
    "bread": "00000000-0000-4000-8000-0000000000a2",
    "bread2": "00000000-0000-4000-8000-0000000000a3",
    "friend_pie": "00000000-0000-4000-8000-0000000000b1",
}


def _summary(rid: str, title: str, labels: list[str], owner: str = USER_ID, owner_name: str = NAME) -> dict:
    return {
        "id": rid,
        "userId": owner,
        "fromUserId": None,
        "title": title,
        "description": "",
        "yield": "",
        "activeTime": "",
        "totalTime": "",
        "source": "",
        "url": "",
        "folder": "main",
        "createdAt": "2026-01-01T00:00:00.000Z",
        "updatedAt": "2026-01-02T00:00:00.000Z",
        "lastMadeAt": None,
        "rating": None,
        "recipeLabels": [{"label": {"title": label}} for label in labels],
        "recipeImages": [],
        "fromUser": None,
        "user": {"id": owner, "name": owner_name, "handle": None},
    }


OWN_RECIPES = [
    _summary(RECIPE_IDS["bread"], "Bread", ["Baking"]),
    _summary(RECIPE_IDS["bread2"], "Bread", ["Baking", "Quick"]),
    _summary(RECIPE_IDS["soup"], "Lentil soup", ["Dinner"]),
]
FRIEND_RECIPES = [_summary(RECIPE_IDS["friend_pie"], "Apple pie", ["Baking"], FRIEND_ID, FRIEND_NAME)]
FULL_RECIPE = {
    **OWN_RECIPES[2],
    "description": "A weeknight soup.",
    "yield": "4 servings",
    "ingredients": "[Soup]\n1 cup lentils\n\n  2 carrots  \n",
    "instructions": "Rinse the lentils.\n\nSimmer for 30 minutes.",
    "notes": "",
}


async def _get_recipes(method, url, data):
    if data and data.get("userIds") == [FRIEND_ID]:
        recipes = FRIEND_RECIPES
    elif data and data.get("userIds"):
        recipes = []
    else:
        recipes = OWN_RECIPES
    offset, limit = data["offset"], data["limit"]
    return AiohttpClientMockResponse(
        method, url, json={"recipes": recipes[offset : offset + limit], "totalCount": len(recipes)}
    )


async def _get_recipe(method, url, data):
    if url.query.get("id") == FULL_RECIPE["id"]:
        return AiohttpClientMockResponse(method, url, json=FULL_RECIPE)
    return AiohttpClientMockResponse(method, url, status=404, json={"message": "not found"})


async def _search(method, url, data):
    term = data["searchTerm"].casefold()
    pool = FRIEND_RECIPES if data.get("userIds") == [FRIEND_ID] else OWN_RECIPES
    return AiohttpClientMockResponse(method, url, json={"recipes": [r for r in pool if term in r["title"].casefold()]})


SPEC = {"openapi": "3.1.0", "info": {"title": "RecipeSage API"}, "paths": {p: {} for p in SPEC_PATHS}}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let HA load custom_components/recipesage in every test."""
    return


def mock_server(
    aioclient_mock: AiohttpClientMocker,
    api: str = API,
    user_id: str = USER_ID,
    token: str = TOKEN,
    shopping: bool = True,
) -> None:
    """A healthy RecipeSage API at `api`.

    It has no shopping lists or meal plans; `shopping=False` leaves those routes to the test.
    """
    aioclient_mock.get(f"{api}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{api}/compat/v2/users/login", json={"token": token, "userId": user_id, "email": EMAIL})
    aioclient_mock.get(f"{api}/compat/v2/users/getMe", json={"id": user_id, "name": NAME, "handle": None})
    aioclient_mock.get(f"{api}/compat/v2/users/validateSession", json="Valid")
    aioclient_mock.post(f"{api}/compat/v2/users/logout", json="Ok")
    if shopping:
        aioclient_mock.get(f"{api}/compat/v2/shoppingLists/getShoppingLists", json=[])
        aioclient_mock.get(f"{api}/compat/v2/mealPlans/getMealPlans", json=[])
    aioclient_mock.post(f"{api}/compat/v2/recipes/getRecipes", side_effect=_get_recipes)
    aioclient_mock.get(f"{api}/compat/v2/recipes/getRecipe", side_effect=_get_recipe)
    aioclient_mock.post(f"{api}/compat/v2/recipes/searchRecipes", side_effect=_search)
    aioclient_mock.get(
        f"{api}/compat/v2/labels/getLabels",
        json=[{"id": f"l{i}", "title": t} for i, t in enumerate(["Dinner", "Baking", "Quick"])],
    )
    aioclient_mock.get(
        f"{api}/compat/v2/users/getMyFriends",
        json={
            "friends": [
                {"id": FRIEND_ID, "name": FRIEND_NAME, "handle": None, "enableProfile": True, "profileImages": []}
            ],
            "incomingRequests": [],
            "outgoingRequests": [],
        },
    )


@pytest.fixture(autouse=True)
def no_realtime(request: pytest.FixtureRequest) -> Generator[None]:
    """Don't open the realtime websocket in tests, except where a test asks for it."""
    if "realtime" in request.keywords:
        yield
        return
    with patch("custom_components.recipesage.realtime.RealtimeListener.start"):
        yield


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=NAME,
        unique_id=f"{HOST}:{USER_ID}",
        data={"url": API, "verify_ssl": True, "email": EMAIL, CONF_USER_ID: USER_ID, "token": TOKEN},
    )


@pytest.fixture
def mock_setup_entry() -> Generator[None]:
    with patch("custom_components.recipesage.async_setup_entry", return_value=True):
        yield
