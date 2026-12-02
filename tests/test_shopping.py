"""Phase 4: shopping lists as to-do lists, services, external changes and the card commands."""

from __future__ import annotations

from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events, async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.const import (
    DOMAIN,
    EVENT_SHOPPING_LIST_CHANGED,
    POLL_DISCONNECTED,
    SIGNAL_SHOPPING_LIST_UPDATED,
)
from custom_components.recipesage.gateway import Conflict
from custom_components.recipesage.permissions import NotAllowed

from .conftest import SPEC, mock_server
from .test_safety import LIST_ID, FakeLists

ENTITY = "todo.test_cook_groceries"


@pytest.fixture
def fake(aioclient_mock: AiohttpClientMocker) -> FakeLists:
    fake = FakeLists()
    fake.add_shopping("Milk", categoryTitle="::dairy")
    fake.add_shopping("Basil", categoryTitle="Herbs")
    mock_server(aioclient_mock, shopping=False)
    fake.install(aioclient_mock)
    return fake


@pytest.fixture
async def loaded(hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry) -> MockConfigEntry:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


async def items(hass: HomeAssistant, entity_id: str = ENTITY) -> list[dict]:
    result = await hass.services.async_call(
        TODO_DOMAIN, "get_items", {"entity_id": entity_id}, blocking=True, return_response=True
    )
    return result[entity_id]["items"]


def ids(fake: FakeLists) -> dict[str, str]:
    return {item["title"]: item_id for item_id, item in fake.shopping.items()}


# The to-do entity


async def test_todo_list(hass: HomeAssistant, loaded) -> None:
    state = hass.states.get(ENTITY)
    assert state.state == "2"
    assert state.attributes["shopping_list_id"] == LIST_ID
    listed = await items(hass)
    assert [i["summary"] for i in listed] == ["Milk", "Basil"]  # by category: dairy, then Herbs
    assert listed[0]["description"] == "dairy · Added by Creator"


async def test_builtin_todo_actions_go_through_gateway(
    hass: HomeAssistant, loaded, fake: FakeLists, hass_admin_user
) -> None:
    admin = Context(user_id=hass_admin_user.id)
    await hass.services.async_call(
        TODO_DOMAIN, "add_item", {"entity_id": ENTITY, "item": "Eggs"}, blocking=True, context=admin
    )
    assert "Eggs" in ids(fake)
    assert "Eggs" in [i["summary"] for i in await items(hass)]  # shown at once, no poll needed

    await hass.services.async_call(
        TODO_DOMAIN,
        "update_item",
        {"entity_id": ENTITY, "item": "Milk", "status": "completed"},
        blocking=True,
        context=admin,
    )
    assert fake.writes[-1][1]["items"] == [{"id": ids(fake)["Milk"], "completed": True}]

    await hass.services.async_call(
        TODO_DOMAIN,
        "update_item",
        {"entity_id": ENTITY, "item": "Basil", "rename": "Thai basil"},
        blocking=True,
        context=admin,
    )
    assert fake.shopping[ids(fake)["Thai basil"]]["categoryTitle"] == "Herbs"

    await hass.services.async_call(
        TODO_DOMAIN, "remove_item", {"entity_id": ENTITY, "item": "Eggs"}, blocking=True, context=admin
    )
    assert "Eggs" not in ids(fake)

    entries = loaded.runtime_data.journal.entries(10)
    assert [e["action"] for e in entries] == ["delete", "update", "update", "add"]
    assert {e["user_name"] for e in entries} == {hass_admin_user.name}
    milk = next(i for i in await items(hass) if i["summary"] == "Milk")
    assert milk["description"].endswith(f"Last changed in Home Assistant by {hass_admin_user.name}")


async def test_permissions_apply_to_todo(hass: HomeAssistant, loaded, fake: FakeLists, hass_read_only_user) -> None:
    # A read-only user is stopped by Home Assistant itself; an ordinary user by the integration's allowlist.
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            TODO_DOMAIN,
            "add_item",
            {"entity_id": ENTITY, "item": "Eggs"},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    user = await hass.auth.async_create_user("Ordinary user", group_ids=["system-users"])
    with pytest.raises(NotAllowed):
        await hass.services.async_call(
            TODO_DOMAIN,
            "add_item",
            {"entity_id": ENTITY, "item": "Eggs"},
            blocking=True,
            context=Context(user_id=user.id),
        )
    assert "Eggs" not in ids(fake)


async def test_stale_edit_is_refused(hass: HomeAssistant, loaded, fake: FakeLists, hass_admin_user) -> None:
    milk = ids(fake)["Milk"]
    fake.shopping[milk]["title"] = "Whole milk"  # changed in RecipeSage; HA hasn't refreshed yet
    fake.stamp(fake.shopping[milk])
    with pytest.raises(Conflict):
        await hass.services.async_call(
            TODO_DOMAIN,
            "update_item",
            {"entity_id": ENTITY, "item": "Milk", "status": "completed"},
            blocking=True,
            context=Context(user_id=hass_admin_user.id),
        )
    assert fake.shopping[milk]["completed"] is False


async def test_move_is_ha_only(hass: HomeAssistant, loaded, fake: FakeLists, hass_ws_client) -> None:
    writes = len(fake.writes)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "todo/item/move", "entity_id": ENTITY, "uid": ids(fake)["Basil"]})
    assert (await ws.receive_json())["success"]
    assert [i["summary"] for i in await items(hass)] == ["Basil", "Milk"]
    assert len(fake.writes) == writes


# Services


async def test_shopping_services(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    response = await hass.services.async_call(
        DOMAIN,
        "add_shopping_items",
        {"entity_id": ENTITY, "items": ["Eggs", {"title": "Oats", "category": "Breakfast"}]},
        blocking=True,
        return_response=True,
    )
    result = response[ENTITY]
    assert result["journal_id"] and len(result["created_ids"]) == 2
    assert fake.shopping[ids(fake)["Oats"]]["categoryTitle"] == "Breakfast"

    await hass.services.async_call(
        DOMAIN, "check_shopping_items", {"entity_id": ENTITY, "items": ["eggs", "OATS"]}, blocking=True
    )
    assert fake.shopping[ids(fake)["Eggs"]]["completed"] and fake.shopping[ids(fake)["Oats"]]["completed"]

    await hass.services.async_call(
        DOMAIN, "update_shopping_item", {"entity_id": ENTITY, "item": "Milk", "category": "Fridge"}, blocking=True
    )
    assert fake.writes[-1][1]["items"] == [{"id": ids(fake)["Milk"], "categoryTitle": "Fridge"}]

    await hass.services.async_call(
        DOMAIN, "delete_shopping_items", {"entity_id": ENTITY, "checked": True}, blocking=True
    )
    assert sorted(ids(fake)) == ["Basil", "Milk"]

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "check_shopping_items", {"entity_id": ENTITY, "items": ["Caviar"]}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "update_shopping_item", {"entity_id": ENTITY, "item": "Milk"}, blocking=True
        )

    # Undo the delete: both checked items come back.
    await hass.services.async_call(DOMAIN, "undo", {}, blocking=True)
    assert sorted(ids(fake)) == ["Basil", "Eggs", "Milk", "Oats"]


# Changes from outside Home Assistant


async def test_realtime_external_change_fires_event(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    events = async_capture_events(hass, EVENT_SHOPPING_LIST_CHANGED)
    fake.add_shopping("Bread")
    async_dispatcher_send(hass, SIGNAL_SHOPPING_LIST_UPDATED.format(loaded.entry_id), LIST_ID, False)
    await hass.async_block_till_done()
    assert "Bread" in [i["summary"] for i in await items(hass)]
    assert len(events) == 1
    assert (events[0].data["origin"], events[0].data["action"]) == ("external", "sync")
    assert [i["title"] for i in events[0].data["added"]] == ["Bread"]


async def test_own_write_is_not_reported_as_external(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    events = async_capture_events(hass, EVENT_SHOPPING_LIST_CHANGED)
    await hass.services.async_call(
        DOMAIN, "add_shopping_items", {"entity_id": ENTITY, "items": ["Eggs"]}, blocking=True
    )
    reference = fake.writes[-1][1]["reference"]
    # RecipeSage then announces the change; whether or not it's recognised as an echo, nothing new is reported.
    async_dispatcher_send(hass, SIGNAL_SHOPPING_LIST_UPDATED.format(loaded.entry_id), LIST_ID, True)
    async_dispatcher_send(hass, SIGNAL_SHOPPING_LIST_UPDATED.format(loaded.entry_id), LIST_ID, False)
    await hass.async_block_till_done()
    assert [e.data["origin"] for e in events] == ["ha"]
    assert loaded.runtime_data.echoes.is_echo(reference)


async def test_polling_finds_external_changes(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    events = async_capture_events(hass, EVENT_SHOPPING_LIST_CHANGED)
    milk = ids(fake)["Milk"]
    fake.shopping[milk]["completed"] = True
    fake.stamp(fake.shopping[milk])
    async_fire_time_changed(hass, dt_util.utcnow() + POLL_DISCONNECTED)
    await hass.async_block_till_done()
    assert events[0].data["changed"][0]["after"]["completed"] is True
    assert hass.states.get(ENTITY).state == "1"


async def test_server_without_shopping_lists(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    spec = {**SPEC, "paths": {p: v for p, v in SPEC["paths"].items() if "shoppingLists" not in p}}
    aioclient_mock.get("https://recipes.example.com/api/openapi.json", json=spec)
    mock_server(aioclient_mock)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.async_entity_ids(TODO_DOMAIN) == []
    assert config_entry.runtime_data.shopping is None


# Card commands


async def test_card_shopping_commands(
    hass: HomeAssistant, loaded, fake: FakeLists, hass_ws_client, hass_read_only_access_token
) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/shopping/lists"})
    lists = (await ws.receive_json())["result"]
    assert lists == [{"entry_id": loaded.entry_id, "account": loaded.title, "list_id": LIST_ID, "title": "Groceries"}]

    await ws.send_json({"id": 2, "type": f"{DOMAIN}/shopping/subscribe", "list_id": LIST_ID})
    assert (await ws.receive_json())["success"]
    first = (await ws.receive_json())["event"]["items"]
    assert [(i["title"], i["category"]) for i in first] == [("Milk", "dairy"), ("Basil", "Herbs")]

    await ws.send_json({"id": 3, "type": f"{DOMAIN}/shopping/add", "list_id": LIST_ID, "title": "Eggs"})
    # The subscription pushes the new list (possibly before the command's result).
    messages = [await ws.receive_json(), await ws.receive_json()]
    result = next(m for m in messages if m["id"] == 3)
    update = next(m for m in messages if m["id"] == 2)
    assert result["success"] and result["result"]["journal_id"]
    eggs = next(i for i in update["event"]["items"] if i["title"] == "Eggs")
    assert eggs["last_edited_by"] is not None  # the push already knows who made the change

    milk = next(i for i in first if i["title"] == "Milk")
    await ws.send_json(
        {
            "id": 4,
            "type": f"{DOMAIN}/shopping/update",
            "list_id": LIST_ID,
            "item_id": milk["id"],
            "updated_at": "2000-01-01T00:00:00.000Z",
            "completed": True,
        }
    )
    stale = next(m for m in [await ws.receive_json()] if m["id"] == 4)
    assert not stale["success"]  # the card's copy was out of date

    await ws.send_json(
        {
            "id": 5,
            "type": f"{DOMAIN}/shopping/update",
            "list_id": LIST_ID,
            "item_id": milk["id"],
            "updated_at": milk["updated_at"],
            "completed": True,
        }
    )
    messages = [await ws.receive_json(), await ws.receive_json()]
    assert next(m for m in messages if m["id"] == 5)["success"]

    await ws.send_json(
        {
            "id": 6,
            "type": f"{DOMAIN}/undo",
            "journal_id": next(m for m in messages if m["id"] == 5)["result"]["journal_id"],
        }
    )
    messages = [await ws.receive_json(), await ws.receive_json()]
    assert next(m for m in messages if m["id"] == 6)["success"]
    assert fake.shopping[milk["id"]]["completed"] is False

    reader = await hass_ws_client(hass, hass_read_only_access_token)
    await reader.send_json({"id": 1, "type": f"{DOMAIN}/shopping/add", "list_id": LIST_ID, "title": "Caviar"})
    assert not (await reader.receive_json())["success"]
    assert "Caviar" not in ids(fake)

    await ws.send_json({"id": 7, "type": f"{DOMAIN}/shopping/subscribe", "list_id": "not-a-list"})
    assert not (await ws.receive_json())["success"]


async def test_card_adds_ingredients_as_one_change(
    hass: HomeAssistant, loaded, fake: FakeLists, hass_ws_client
) -> None:
    """A recipe's chosen ingredients: several items, linked to the recipe, one change, one undo."""
    ws = await hass_ws_client(hass)
    recipe = "00000000-0000-4000-8000-0000000000a1"
    writes = len(fake.writes)
    await ws.send_json(
        {"id": 1, "type": f"{DOMAIN}/shopping/add", "list_id": LIST_ID, "titles": ["Lentils", "2 carrots"],
         "recipe_id": recipe}
    )  # fmt: skip
    result = await ws.receive_json()
    assert result["success"], result
    assert len(fake.writes) == writes + 1  # one create call
    added = {i["title"]: i for i in fake.shopping.values() if i["title"] in ("Lentils", "2 carrots")}
    assert {i["recipeId"] for i in added.values()} == {recipe}

    await ws.send_json({"id": 2, "type": f"{DOMAIN}/undo", "journal_id": result["result"]["journal_id"]})
    assert (await ws.receive_json())["success"]
    assert not any(i["title"] in ("Lentils", "2 carrots") for i in fake.shopping.values())

    for msg_id, bad in [
        (3, {"titles": []}),
        (4, {"title": "Milk", "titles": ["Eggs"]}),
        (5, {}),
        (6, {"titles": [""]}),
    ]:
        await ws.send_json({"id": msg_id, "type": f"{DOMAIN}/shopping/add", "list_id": LIST_ID, **bad})
        assert not (await ws.receive_json())["success"], bad
