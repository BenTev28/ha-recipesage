"""Phase 2: the read-only recipe book (client, pick lists, services, card commands, options)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse

from custom_components.recipesage.api import ApiError, RecipeSageClient
from custom_components.recipesage.const import CONF_FRIEND_LISTS, CONF_LABEL_LISTS, CONF_USER_ID, DOMAIN
from custom_components.recipesage.models import split_lines

from .conftest import (
    API,
    EMAIL,
    FRIEND_ID,
    FRIEND_NAME,
    FULL_RECIPE,
    NAME,
    RECIPE_IDS,
    TOKEN,
    USER_ID,
    _summary,
    mock_server,
)

# Routes the integration may call in phase 2. Anything else (above all, a
# create/update/delete route) would break the read-only requirement.
READ_ONLY_ROUTES = {
    "/api/openapi.json",
    "/api/compat/v2/users/validateSession",
    "/api/compat/v2/users/getMe",
    "/api/compat/v2/users/getMyFriends",
    "/api/compat/v2/recipes/getRecipes",
    "/api/compat/v2/recipes/getRecipe",
    "/api/compat/v2/recipes/searchRecipes",
    "/api/compat/v2/labels/getLabels",
    "/api/compat/v2/shoppingLists/getShoppingLists",
    "/api/compat/v2/mealPlans/getMealPlans",
}


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
async def loaded(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> MockConfigEntry:
    mock_server(aioclient_mock)
    await _setup(hass, config_entry)
    return config_entry


# Client and models


def test_split_lines() -> None:
    assert split_lines("[Soup]\n1 cup lentils\n\n  2 carrots  \n") == ["[Soup]", "1 cup lentils", "2 carrots"]
    assert split_lines(None) == []


async def test_get_recipes_pages_through_everything(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    many = [_summary(f"00000000-0000-4000-8000-{i:012d}", f"Recipe {i:03d}", []) for i in range(450)]

    async def pages(method, url, data):
        return AiohttpClientMockResponse(
            method,
            url,
            json={"recipes": many[data["offset"] : data["offset"] + data["limit"]], "totalCount": len(many)},
        )

    aioclient_mock.post(f"{API}/compat/v2/recipes/getRecipes", side_effect=pages)
    recipes = await RecipeSageClient(async_get_clientsession(hass), API, TOKEN).get_recipes()
    assert len(recipes) == 450
    assert [call[2]["offset"] for call in aioclient_mock.mock_calls] == [0, 200, 400]
    assert all(call[2]["limit"] == 200 and call[2]["folder"] == "main" for call in aioclient_mock.mock_calls)


async def test_get_recipe_parses_lists(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_server(aioclient_mock)
    recipe = await RecipeSageClient(async_get_clientsession(hass), API, TOKEN).get_recipe(RECIPE_IDS["soup"])
    assert recipe.ingredients == ["[Soup]", "1 cup lentils", "2 carrots"]
    assert recipe.instructions == ["Rinse the lentils.", "Simmer for 30 minutes."]
    assert recipe.servings == "4 servings"
    assert recipe.labels == ("Dinner",)
    assert recipe.owner_name == NAME


async def test_malformed_response(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.post(f"{API}/compat/v2/recipes/getRecipes", json={"recipes": [{"no": "id"}], "totalCount": 1})
    with pytest.raises(ApiError):
        await RecipeSageClient(async_get_clientsession(hass), API, TOKEN).get_recipes()


# Pick lists


async def test_recipes_pick_list(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    state = hass.states.get("select.test_cook_recipes")
    assert state is not None
    assert state.attributes["options"] == ["Bread", "Bread (2)", "Lentil soup"]
    assert state.state == "unknown"

    await hass.services.async_call(
        "select", "select_option", {"entity_id": "select.test_cook_recipes", "option": "Bread (2)"}, blocking=True
    )
    state = hass.states.get("select.test_cook_recipes")
    assert state.state == "Bread (2)"
    assert state.attributes["recipe_id"] == RECIPE_IDS["bread2"]


async def test_label_and_friend_pick_lists(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    mock_server(aioclient_mock)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data=config_entry.data,
        options={CONF_LABEL_LISTS: ["Baking", "Gone"], CONF_FRIEND_LISTS: [FRIEND_ID, "not-a-friend"]},
    )
    await _setup(hass, entry)
    assert hass.states.get("select.test_cook_recipes_baking").attributes["options"] == ["Bread", "Bread (2)"]
    assert hass.states.get("select.test_cook_sam_s_recipes").attributes["options"] == ["Apple pie"]
    # Labels and friends that no longer exist get no entity.
    assert len(hass.states.async_entity_ids("select")) == 3


async def test_selection_is_restored_by_recipe_id(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    mock_restore_cache(hass, [State("select.test_cook_recipes", "Old title", {"recipe_id": RECIPE_IDS["soup"]})])
    mock_server(aioclient_mock)
    await _setup(hass, config_entry)
    # The recipe was renamed since; the selection follows its ID.
    assert hass.states.get("select.test_cook_recipes").state == "Lentil soup"


async def test_setup_uses_only_read_routes(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded) -> None:
    await hass.services.async_call(
        DOMAIN, "get_recipe", {"recipe_id": RECIPE_IDS["soup"]}, blocking=True, return_response=True
    )
    await hass.services.async_call(DOMAIN, "search_recipes", {"query": "bread"}, blocking=True, return_response=True)
    assert {call[1].path for call in aioclient_mock.mock_calls} <= READ_ONLY_ROUTES


# Services


async def test_get_recipe_by_id(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    response = await hass.services.async_call(
        DOMAIN, "get_recipe", {"recipe_id": RECIPE_IDS["soup"]}, blocking=True, return_response=True
    )
    assert response["title"] == "Lentil soup"
    assert response["ingredients"] == ["[Soup]", "1 cup lentils", "2 carrots"]
    assert response["instructions"] == ["Rinse the lentils.", "Simmer for 30 minutes."]


async def test_get_recipe_from_pick_list(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    with pytest.raises(ServiceValidationError) as nothing:
        await hass.services.async_call(
            DOMAIN, "get_recipe", {"entity_id": "select.test_cook_recipes"}, blocking=True, return_response=True
        )
    assert nothing.value.translation_key == "nothing_selected"
    await hass.services.async_call(
        "select", "select_option", {"entity_id": "select.test_cook_recipes", "option": "Lentil soup"}, blocking=True
    )
    response = await hass.services.async_call(
        DOMAIN, "get_recipe", {"entity_id": "select.test_cook_recipes"}, blocking=True, return_response=True
    )
    assert response["id"] == RECIPE_IDS["soup"]


async def test_get_recipe_not_found(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    with pytest.raises(HomeAssistantError) as failed:
        await hass.services.async_call(
            DOMAIN,
            "get_recipe",
            {"recipe_id": "00000000-0000-4000-8000-00000000dead"},
            blocking=True,
            return_response=True,
        )
    assert failed.value.translation_key == "request_failed"


async def test_search_recipes(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    response = await hass.services.async_call(
        DOMAIN, "search_recipes", {"query": "bread"}, blocking=True, return_response=True
    )
    assert [r["id"] for r in response["recipes"]] == [RECIPE_IDS["bread"], RECIPE_IDS["bread2"]]

    response = await hass.services.async_call(
        DOMAIN, "search_recipes", {"query": "pie", "friend": FRIEND_NAME.lower()}, blocking=True, return_response=True
    )
    assert [r["title"] for r in response["recipes"]] == ["Apple pie"]

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "search_recipes", {"query": "pie", "friend": "Nobody"}, blocking=True, return_response=True
        )


async def test_two_accounts_need_choosing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, loaded: MockConfigEntry
) -> None:
    other_api = "https://other.example.com/api"
    mock_server(aioclient_mock, api=other_api)
    other = MockConfigEntry(
        domain=DOMAIN,
        title="Other",
        unique_id="other.example.com:x",
        data={"url": other_api, "verify_ssl": True, "email": EMAIL, CONF_USER_ID: USER_ID, "token": TOKEN},
    )
    await _setup(hass, other)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "search_recipes", {"query": "x"}, blocking=True, return_response=True)
    response = await hass.services.async_call(
        DOMAIN,
        "search_recipes",
        {"query": "soup", "config_entry_id": loaded.entry_id},
        blocking=True,
        return_response=True,
    )
    assert len(response["recipes"]) == 1


# Card websocket commands


async def test_card_commands(hass: HomeAssistant, hass_ws_client, loaded: MockConfigEntry) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/recipes/sources", "entry_id": loaded.entry_id})
    sources = (await ws.receive_json())["result"]
    assert sources["labels"] == ["Baking", "Dinner", "Quick"]
    assert sources["friends"] == [{"id": FRIEND_ID, "name": FRIEND_NAME}]

    await ws.send_json({"id": 2, "type": f"{DOMAIN}/recipes/list", "label": "Baking"})
    result = (await ws.receive_json())["result"]
    assert [r["title"] for r in result["recipes"]] == ["Bread", "Bread"]

    await ws.send_json({"id": 3, "type": f"{DOMAIN}/recipes/list", "query": "LENTIL"})
    assert (await ws.receive_json())["result"]["total"] == 1

    await ws.send_json({"id": 4, "type": f"{DOMAIN}/recipes/list", "source": FRIEND_ID})
    assert [r["title"] for r in (await ws.receive_json())["result"]["recipes"]] == ["Apple pie"]

    await ws.send_json({"id": 5, "type": f"{DOMAIN}/recipes/list", "source": "00000000-0000-4000-8000-000000000bad"})
    response = await ws.receive_json()
    assert not response["success"]

    await ws.send_json({"id": 6, "type": f"{DOMAIN}/recipes/get", "recipe_id": RECIPE_IDS["soup"]})
    recipe = (await ws.receive_json())["result"]
    assert recipe["instructions"] == ["Rinse the lentils.", "Simmer for 30 minutes."]
    assert TOKEN not in str(recipe)

    await ws.send_json({"id": 7, "type": f"{DOMAIN}/recipes/list", "entry_id": "nope"})
    assert not (await ws.receive_json())["success"]


# Options


async def test_options_flow(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    result = await hass.config_entries.options.async_init(loaded.entry_id)
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "pick_lists"})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_LABEL_LISTS: ["Dinner"], CONF_FRIEND_LISTS: [FRIEND_ID]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert loaded.options == {CONF_LABEL_LISTS: ["Dinner"], CONF_FRIEND_LISTS: [FRIEND_ID]}
    # The entry reloaded, so the new pick lists exist.
    assert hass.states.get("select.test_cook_recipes_dinner").attributes["options"] == ["Lentil soup"]
    assert hass.states.get("select.test_cook_sam_s_recipes") is not None


async def test_full_recipe_fixture_is_generic() -> None:
    """Guard against real data creeping into fixtures (CLAUDE.md rule 4)."""
    assert "example" in API and FULL_RECIPE["title"] == "Lentil soup"
