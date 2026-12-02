"""Phase 5: meal plans as calendars, the meal plan services, outside changes and the card commands."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events, async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.const import (
    CONF_MEAL_PLAN_WRITERS,
    DOMAIN,
    EVENT_MEAL_PLAN_CHANGED,
    POLL_DISCONNECTED,
    SIGNAL_MEAL_PLAN_UPDATED,
)
from custom_components.recipesage.gateway import MEAL_PLAN_FUTURE, Conflict
from custom_components.recipesage.permissions import NotAllowed

from .conftest import RECIPE_IDS, SPEC, mock_server
from .test_safety import PLAN_ID, FakeLists

ENTITY = "calendar.test_cook_dinners"


def day(offset: int) -> str:
    return (dt_util.now().date() + timedelta(days=offset)).isoformat()


@pytest.fixture
def fake(aioclient_mock: AiohttpClientMocker) -> FakeLists:
    fake = FakeLists()
    fake.add_meal("Lentil soup", day(0), "dinner", recipeId=RECIPE_IDS["soup"], recipe={"title": "Lentil soup"})
    fake.add_meal("Porridge", day(1), "breakfast", notes="With apples")
    fake.add_meal("Salad", day(1), "dinner")
    mock_server(aioclient_mock, shopping=False)
    fake.install(aioclient_mock)
    return fake


@pytest.fixture
async def loaded(hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry) -> MockConfigEntry:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


async def events(hass: HomeAssistant, start: int = -1, end: int = 8) -> list[dict]:
    now = dt_util.start_of_local_day()
    result = await hass.services.async_call(
        CALENDAR_DOMAIN,
        "get_events",
        {
            "entity_id": ENTITY,
            "start_date_time": now + timedelta(days=start),
            "end_date_time": now + timedelta(days=end),
        },
        blocking=True,
        return_response=True,
    )
    return result[ENTITY]["events"]


def ids(fake: FakeLists) -> dict[str, str]:
    return {item["title"]: item_id for item_id, item in fake.meals.items()}


async def call(hass: HomeAssistant, service: str, data: dict, context: Context | None = None):
    """Call a meal plan service on the calendar; returns its response."""
    responds = service != "reorder_meal_plan_items"
    result = await hass.services.async_call(
        DOMAIN, service, {"entity_id": ENTITY, **data}, blocking=True, return_response=responds, context=context
    )
    return result[ENTITY] if responds else None


async def setup_with_options(hass: HomeAssistant, config_entry: MockConfigEntry, options: dict) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data=dict(config_entry.data),
        options=options,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def receive(ws, msg_id: int) -> tuple[dict, list[dict]]:
    """The result of command `msg_id`, and the subscription pushes that arrived before it, in any order."""
    pushes = []
    while True:
        msg = await ws.receive_json()
        if msg["type"] == "result" and msg["id"] == msg_id:
            return msg, pushes
        pushes.append(msg["event"])


async def next_push(ws, msg_id: int, pushes: list[dict]) -> dict:
    """The latest subscription push after command `msg_id` ran."""
    return pushes[-1] if pushes else (await ws.receive_json())["event"]


# The calendar entity


async def test_calendar(hass: HomeAssistant, loaded) -> None:
    state = hass.states.get(ENTITY)
    assert state.state == "on"  # today has an item (all day)
    assert state.attributes["message"] == "Dinner: Lentil soup"
    assert state.attributes["meal_plan_id"] == PLAN_ID
    assert state.attributes["meals"] == ["breakfast", "lunch", "dinner", "snacks", "other"]
    listed = await events(hass)
    # By date, then the plan's meal order.
    assert [e["summary"] for e in listed] == ["Dinner: Lentil soup", "Breakfast: Porridge", "Dinner: Salad"]
    assert listed[0]["start"] == day(0)
    assert listed[0]["end"] == day(1)
    assert listed[1]["description"] == "With apples\nAdded by Creator"


async def test_custom_meals_set_the_order(hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry) -> None:
    fake.meal_options = "#ff0000 Dinner\n#00ff00 Breakfast"
    fake.meals.clear()
    fake.add_meal("Toast", day(1), "Breakfast")
    fake.add_meal("Stew", day(1), "Dinner")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(ENTITY).attributes["meals"] == ["Dinner", "Breakfast"]
    assert [e["summary"] for e in await events(hass)] == ["Dinner: Stew", "Breakfast: Toast"]


async def test_calendar_is_read_only(hass: HomeAssistant, loaded) -> None:
    # HA's calendar panel doesn't say which user is acting, so changes go through services instead.
    assert hass.states.get(ENTITY).attributes.get("supported_features", 0) == 0
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            CALENDAR_DOMAIN,
            "create_event",
            {"entity_id": ENTITY, "summary": "Pizza", "start_date": day(2), "end_date": day(3)},
            blocking=True,
        )


async def test_events_outside_the_window_are_fetched(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    far = (dt_util.now().date() + MEAL_PLAN_FUTURE + timedelta(days=10)).isoformat()
    fake.add_meal("Feast", far, "dinner")
    assert "Feast" not in [i.title for i in loaded.runtime_data.meal_plans.data.items[PLAN_ID]]
    offset = (date.fromisoformat(far) - dt_util.now().date()).days
    assert [e["summary"] for e in await events(hass, offset, offset + 1)] == ["Dinner: Feast"]


# Services


async def test_add_by_recipe_title(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    result = await call(hass, "add_meal_plan_item", {"date": day(2), "meal": "Dinner", "recipe": "lentil SOUP"})
    added = fake.meals[result["created_ids"][0]]
    assert (added["title"], added["recipeId"], added["meal"], added["scheduledDate"]) == (
        "Lentil soup",
        RECIPE_IDS["soup"],
        "dinner",  # the plan's own spelling
        day(2),
    )
    assert result["journal_id"]
    assert "Dinner: Lentil soup" in [e["summary"] for e in await events(hass, 2, 3)]


async def test_add_by_title_and_recipe_id(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    await call(hass, "add_meal_plan_item", {"date": day(3), "meal": "lunch", "title": "Leftovers", "notes": "Fridge"})
    await call(
        hass, "add_meal_plan_item", {"date": day(3), "meal": "lunch", "recipe": RECIPE_IDS["bread"], "title": "Toast"}
    )
    items = {i["title"]: i for i in fake.meals.values()}
    assert (items["Leftovers"]["recipeId"], items["Leftovers"]["notes"]) == (None, "Fridge")
    assert items["Toast"]["recipeId"] == RECIPE_IDS["bread"]


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"meal": "Brunch", "title": "Eggs"}, "unknown_meal"),
        ({"meal": "dinner", "recipe": "Bread"}, "ambiguous_recipe"),  # two recipes have that title
        ({"meal": "dinner", "recipe": "Cake"}, "unknown_recipe"),
        ({"meal": "dinner", "recipe": "00000000-0000-4000-8000-00000000ffff"}, "unknown_recipe"),
        ({"meal": "dinner"}, "recipe_or_title"),
    ],
)
async def test_add_refused(hass: HomeAssistant, loaded, fake: FakeLists, data: dict, key: str) -> None:
    before = dict(fake.meals)
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "add_meal_plan_item", {"date": day(2), **data})
    assert err.value.translation_key == key
    assert fake.meals == before


async def test_move_and_edit(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    salad = ids(fake)["Salad"]
    result = await call(hass, "update_meal_plan_item", {"item": "salad", "date": day(4), "meal": "LUNCH"})
    assert (fake.meals[salad]["scheduledDate"], fake.meals[salad]["meal"]) == (day(4), "lunch")
    # The API replaces whole items, so untouched fields are sent unchanged.
    assert fake.writes[-1][1]["items"][0]["title"] == "Salad"
    await call(hass, "update_meal_plan_item", {"item": salad, "title": "Greek salad", "notes": "Feta"})
    assert (fake.meals[salad]["title"], fake.meals[salad]["notes"]) == ("Greek salad", "Feta")

    # The item changed again since the move, so undoing the move is refused.
    with pytest.raises(Conflict):
        await hass.services.async_call(DOMAIN, "undo", {"journal_id": result["journal_id"]}, blocking=True)
    assert fake.meals[salad]["scheduledDate"] == day(4)


async def test_undo_move(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    salad = ids(fake)["Salad"]
    result = await call(hass, "update_meal_plan_item", {"item": "Salad", "date": day(5)})
    await hass.services.async_call(DOMAIN, "undo", {"journal_id": result["journal_id"]}, blocking=True)
    assert fake.meals[salad]["scheduledDate"] == day(1)


async def test_titles_pick_the_nearest_upcoming_item(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    past = fake.add_meal("Pizza", day(-3), "dinner")
    soon = fake.add_meal("Pizza", day(2), "dinner")
    later = fake.add_meal("Pizza", day(6), "dinner")
    await loaded.runtime_data.meal_plans.async_refresh()
    await call(hass, "update_meal_plan_item", {"item": "pizza", "notes": "Soon"})
    assert fake.meals[soon]["notes"] == "Soon"
    await call(hass, "update_meal_plan_item", {"item": "Pizza", "item_date": day(6), "notes": "Later"})
    assert fake.meals[later]["notes"] == "Later"
    # The same title twice removes two items.
    await call(hass, "delete_meal_plan_items", {"items": ["Pizza", "Pizza"]})
    assert soon not in fake.meals and later not in fake.meals and past in fake.meals
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "delete_meal_plan_items", {"items": ["Pizza"], "date": day(2)})
    assert err.value.translation_key == "unknown_meal_item"


async def test_nothing_to_change(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "update_meal_plan_item", {"item": "Salad"})
    assert err.value.translation_key == "nothing_to_change"
    writes = len(fake.writes)
    assert await call(hass, "update_meal_plan_item", {"item": "Salad", "meal": "dinner"}) == {"journal_id": None}
    assert len(fake.writes) == writes


async def test_meal_spelling_alone_is_not_a_change(
    hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry
) -> None:
    # A plan with its own meals ("Dinner") can hold items saved as "dinner".
    fake.meal_options = "Breakfast\nDinner"
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    salad = ids(fake)["Salad"]
    await call(hass, "update_meal_plan_item", {"item": "Salad", "meal": "Dinner", "title": "Green salad"})
    assert (fake.meals[salad]["meal"], fake.meals[salad]["title"]) == ("dinner", "Green salad")
    assert await call(hass, "update_meal_plan_item", {"item": salad, "meal": "DINNER"}) == {"journal_id": None}


async def test_reorder_is_kept_in_home_assistant(
    hass: HomeAssistant, loaded, fake: FakeLists, hass_storage: dict
) -> None:
    fake.add_meal("Bread", day(1), "dinner")
    await loaded.runtime_data.meal_plans.async_refresh()
    writes = len(fake.writes)
    await call(hass, "reorder_meal_plan_items", {"date": day(1), "meal": "Dinner", "items": ["Bread"]})
    assert [e["summary"] for e in await events(hass, 1, 2)] == ["Breakfast: Porridge", "Dinner: Bread", "Dinner: Salad"]
    assert len(fake.writes) == writes  # nothing sent to RecipeSage
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "reorder_meal_plan_items", {"date": day(1), "meal": "dinner", "items": ["Porridge"]})
    assert err.value.translation_key == "unknown_meal_item"


async def test_permissions(
    hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry, hass_admin_user
) -> None:
    user = await hass.auth.async_create_user("Cook", group_ids=["system-users"])
    await setup_with_options(hass, config_entry, {CONF_MEAL_PLAN_WRITERS: [hass_admin_user.id]})
    cook = Context(user_id=user.id)
    for service, data in [
        ("add_meal_plan_item", {"date": day(2), "meal": "dinner", "title": "Tacos"}),
        ("update_meal_plan_item", {"item": "Salad", "date": day(3)}),
        ("delete_meal_plan_items", {"items": ["Salad"]}),
        ("reorder_meal_plan_items", {"date": day(1), "meal": "dinner", "items": ["Salad"]}),
    ]:
        with pytest.raises(NotAllowed):
            await call(hass, service, data, cook)
    assert [i["title"] for i in fake.meals.values()] == ["Lentil soup", "Porridge", "Salad"]
    await call(hass, "delete_meal_plan_items", {"items": ["Salad"]}, Context(user_id=hass_admin_user.id))
    assert "Salad" not in ids(fake)


async def test_conflict_from_stale_card(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    salad = ids(fake)["Salad"]
    seen = fake.meals[salad]["updatedAt"]
    fake.meals[salad]["notes"] = "Changed in the app"
    fake.stamp(fake.meals[salad])
    with pytest.raises(Conflict):
        await loaded.runtime_data.gateway.async_update(
            "meal_plan", PLAN_ID, {salad: {"date": day(4)}}, None, {salad: seen}
        )
    assert fake.meals[salad]["scheduledDate"] == day(1)


# Changes from outside Home Assistant


async def test_realtime_external_change_fires_event(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    captured = async_capture_events(hass, EVENT_MEAL_PLAN_CHANGED)
    fake.add_meal("Curry", day(2), "dinner")
    async_dispatcher_send(hass, SIGNAL_MEAL_PLAN_UPDATED.format(loaded.entry_id), PLAN_ID, False)
    await hass.async_block_till_done()
    assert "Dinner: Curry" in [e["summary"] for e in await events(hass)]
    assert len(captured) == 1
    assert (captured[0].data["origin"], captured[0].data["kind"]) == ("external", "meal_plan")
    assert [i["title"] for i in captured[0].data["added"]] == ["Curry"]


async def test_own_write_is_not_reported_as_external(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    captured = async_capture_events(hass, EVENT_MEAL_PLAN_CHANGED)
    await call(hass, "add_meal_plan_item", {"date": day(2), "meal": "dinner", "title": "Tacos"})
    async_dispatcher_send(hass, SIGNAL_MEAL_PLAN_UPDATED.format(loaded.entry_id), PLAN_ID, False)
    await hass.async_block_till_done()
    assert [e.data["origin"] for e in captured] == ["ha"]


async def test_polling_finds_external_changes(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    captured = async_capture_events(hass, EVENT_MEAL_PLAN_CHANGED)
    salad = ids(fake)["Salad"]
    fake.meals[salad]["scheduledDate"] = day(3)
    fake.stamp(fake.meals[salad])
    async_fire_time_changed(hass, dt_util.utcnow() + POLL_DISCONNECTED)
    await hass.async_block_till_done()
    assert captured[0].data["changed"][0]["after"]["date"] == day(3)


async def test_items_leaving_the_window_are_not_removals(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    coordinator = loaded.runtime_data.meal_plans
    old = coordinator.data.items[PLAN_ID]
    captured = async_capture_events(hass, EVENT_MEAL_PLAN_CHANGED)
    # Once the window has moved past today, today's item is no longer fetched; that alone isn't a change.
    later = dt_util.now().date() + timedelta(days=1)
    with patch(
        "custom_components.recipesage.meal_plans.meal_plan_window", return_value=(later, later + MEAL_PLAN_FUTURE)
    ):
        coordinator._fire_external(PLAN_ID, old, [i for i in old if i.date > day(0)])
    assert captured == []


async def test_server_without_meal_plans(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    spec = {**SPEC, "paths": {p: v for p, v in SPEC["paths"].items() if "mealPlans" not in p}}
    aioclient_mock.get("https://recipes.example.com/api/openapi.json", json=spec)
    mock_server(aioclient_mock)
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.async_entity_ids(CALENDAR_DOMAIN) == []
    assert config_entry.runtime_data.meal_plans is None


# Card commands


async def test_card_meal_plan_commands(hass: HomeAssistant, loaded, fake: FakeLists, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/meal_plan/plans"})
    plans = (await ws.receive_json())["result"]
    assert plans == [
        {
            "entry_id": loaded.entry_id,
            "account": "Test Cook",
            "plan_id": PLAN_ID,
            "title": "Dinners",
            "meals": [
                {"value": m, "label": m.capitalize()} for m in ["breakfast", "lunch", "dinner", "snacks", "other"]
            ],
        }
    ]

    base = {"entry_id": loaded.entry_id, "plan_id": PLAN_ID}
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/meal_plan/subscribe", **base, "start": day(1), "end": day(7)})
    assert (await ws.receive_json())["success"]
    pushed = (await ws.receive_json())["event"]
    assert [i["title"] for i in pushed["items"]] == ["Porridge", "Salad"]
    assert pushed["window"]["start"] < day(0) < pushed["window"]["end"]
    salad = pushed["items"][1]
    assert (salad["meal"], salad["created_by"], salad["last_edited_by"]) == ("dinner", "Creator", None)

    await ws.send_json(
        {"id": 3, "type": f"{DOMAIN}/meal_plan/add", **base, "date": day(1), "meal": "Dinner", "title": "Toast",
         "recipe_id": RECIPE_IDS["bread"]}
    )  # fmt: skip
    added, pushes = await receive(ws, 3)
    assert added["success"] and added["result"]["journal_id"]
    pushed = await next_push(ws, 3, pushes)
    assert [i["title"] for i in pushed["items"]] == ["Porridge", "Salad", "Toast"]
    toast = pushed["items"][2]
    assert toast["last_edited_by"] is not None

    await ws.send_json(
        {"id": 4, "type": f"{DOMAIN}/meal_plan/reorder", **base, "date": day(1), "meal": "dinner",
         "item_ids": [toast["id"]]}
    )  # fmt: skip
    result, pushes = await receive(ws, 4)
    assert result["success"]
    pushed = await next_push(ws, 4, pushes)
    assert [i["title"] for i in pushed["items"]] == ["Porridge", "Toast", "Salad"]

    await ws.send_json(
        {"id": 5, "type": f"{DOMAIN}/meal_plan/update", **base, "item_id": salad["id"],
         "updated_at": salad["updated_at"], "date": day(2), "meal": "lunch"}
    )  # fmt: skip
    result, pushes = await receive(ws, 5)
    assert result["success"]
    pushed = await next_push(ws, 5, pushes)
    moved = next(i for i in pushed["items"] if i["id"] == salad["id"])
    assert (moved["date"], moved["meal"]) == (day(2), "lunch")

    # A stale version is refused rather than overwriting the newer one.
    await ws.send_json(
        {"id": 6, "type": f"{DOMAIN}/meal_plan/update", **base, "item_id": salad["id"],
         "updated_at": salad["updated_at"], "title": "Old"}
    )  # fmt: skip
    refused, _ = await receive(ws, 6)
    assert not refused["success"] and "Salad" in refused["error"]["message"]

    await ws.send_json(
        {"id": 7, "type": f"{DOMAIN}/meal_plan/delete", **base, "items": {moved["id"]: moved["updated_at"]}}
    )
    assert (await receive(ws, 7))[0]["success"]
    assert salad["id"] not in fake.meals

    await ws.send_json({"id": 8, "type": f"{DOMAIN}/meal_plan/add", **base, "date": day(1), "meal": "Brunch",
                        "title": "Eggs"})  # fmt: skip
    assert not (await receive(ws, 8))[0]["success"]


async def test_card_commands_check_permissions(
    hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry, hass_ws_client, hass_admin_user
) -> None:
    entry = await setup_with_options(hass, config_entry, {CONF_MEAL_PLAN_WRITERS: []})
    ws = await hass_ws_client(hass)  # an admin, but not on the list
    base = {"entry_id": entry.entry_id, "plan_id": PLAN_ID}
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/meal_plan/add", **base, "date": day(1), "meal": "dinner",
                        "title": "Eggs"})  # fmt: skip
    assert not (await ws.receive_json())["success"]
    await ws.send_json({"id": 2, "type": f"{DOMAIN}/meal_plan/reorder", **base, "date": day(1), "meal": "dinner",
                        "item_ids": [ids(fake)["Salad"]]})  # fmt: skip
    assert not (await ws.receive_json())["success"]
    assert [i["title"] for i in fake.meals.values()] == ["Lentil soup", "Porridge", "Salad"]


async def test_entry_removal_removes_meal_plan_order(
    hass: HomeAssistant, loaded, fake: FakeLists, hass_storage: dict
) -> None:
    await call(hass, "reorder_meal_plan_items", {"date": day(1), "meal": "dinner", "items": ["Salad"]})
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=10))
    await hass.async_block_till_done()
    key = f"{DOMAIN}.meal_plan_order.{loaded.entry_id}"
    assert key in hass_storage
    await hass.config_entries.async_remove(loaded.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage
