"""Phase 3: permissions, the write gateway, conflicts, the audit journal, undo and realtime."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import itertools
import json
import logging
from typing import Any

import aiohttp
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.dispatcher import async_dispatcher_connect
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events, flush_store
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse

from custom_components.recipesage.audit import RESULT_DENIED, RESULT_DONE, RESULT_REFUSED, RESULT_UNDONE
from custom_components.recipesage.const import (
    CONF_ALLOW_AUTOMATIONS,
    CONF_AUDIT_MAX_ENTRIES,
    CONF_SHOPPING_LIST_WRITERS,
    DOMAIN,
    EVENT_MEAL_PLAN_CHANGED,
    EVENT_SHOPPING_LIST_CHANGED,
    KIND_MEAL_PLAN,
    KIND_SHOPPING_LIST,
    SIGNAL_MEAL_PLAN_UPDATED,
    SIGNAL_SHOPPING_LIST_UPDATED,
)
from custom_components.recipesage.gateway import Conflict, EchoTracker, diff_items
from custom_components.recipesage.logbook import describe_change
from custom_components.recipesage.permissions import NotAllowed
from custom_components.recipesage.realtime import RealtimeListener

from .conftest import API, TOKEN, mock_server

LIST_ID = "00000000-0000-4000-8000-00000000c001"
PLAN_ID = "00000000-0000-4000-8000-00000000d001"
SHOP = f"{API}/compat/v2/shoppingLists"
MEALS = f"{API}/compat/v2/mealPlans"


class FakeLists:
    """A tiny stateful RecipeSage: shopping list and meal plan items that really change."""

    def __init__(self) -> None:
        self._ids = (f"00000000-0000-4000-8000-{n:012d}" for n in itertools.count(1000))
        self._clock = (f"2026-12-01T00:00:{n:02d}.000Z" for n in itertools.count())
        self.shopping: dict[str, dict[str, Any]] = {}
        self.meals: dict[str, dict[str, Any]] = {}
        self.meal_options: str | None = None  # the plan's customMealOptions
        self.writes: list[tuple[str, dict[str, Any]]] = []

    def stamp(self, item: dict[str, Any]) -> None:
        item["updatedAt"] = next(self._clock)

    def add_shopping(self, title: str, **fields: Any) -> str:
        item_id = next(self._ids)
        item = {
            "id": item_id,
            "shoppingListId": LIST_ID,
            "title": title,
            "completed": False,
            "categoryTitle": "::other",
            "recipeId": None,
            "groupTitle": title,
            "createdAt": "2026-12-01T00:00:00.000Z",
            "user": {"id": "u", "name": "Creator", "handle": None},
            "recipe": None,
            **fields,
        }
        self.stamp(item)
        self.shopping[item_id] = item
        return item_id

    def add_meal(self, title: str, date: str, meal: str, **fields: Any) -> str:
        item_id = next(self._ids)
        item = {
            "id": item_id,
            "mealPlanId": PLAN_ID,
            "title": title,
            "scheduledDate": date,
            "scheduled": None,
            "meal": meal,
            "notes": "",
            "recipeId": None,
            "recipe": None,
            "shoppingListItems": [],
            "createdAt": "2026-12-01T00:00:00.000Z",
            "user": {"id": "u", "name": "Creator", "handle": None},
            **fields,
        }
        self.stamp(item)
        self.meals[item_id] = item
        return item_id

    def install(self, aioclient_mock: AiohttpClientMocker) -> None:
        def ok(method, url, body=None):
            return AiohttpClientMockResponse(method, url, json=body if body is not None else {"reference": "x"})

        async def shopping_items(method, url, data):
            return ok(method, url, list(self.shopping.values()))

        async def create_shopping(method, url, data):
            self.writes.append(("createShoppingListItems", data))
            for item in data["items"]:
                self.add_shopping(
                    item["title"],
                    completed=item.get("completed", False),
                    categoryTitle=item.get("categoryTitle", "::other"),
                    recipeId=item["recipeId"],
                )
            return ok(method, url)

        async def update_shopping(method, url, data):
            self.writes.append(("updateShoppingListItems", data))
            for change in data["items"]:
                item = self.shopping[change["id"]]
                item.update({k: v for k, v in change.items() if k != "id"})
                self.stamp(item)
            return ok(method, url)

        async def delete_shopping(method, url, data):
            self.writes.append(("deleteShoppingListItems", data))
            for item_id in data["ids"]:
                self.shopping.pop(item_id, None)
            return ok(method, url)

        async def meal_items(method, url, data):
            start, end = url.query["startDate"], url.query["endDate"]
            return ok(method, url, [m for m in self.meals.values() if start <= m["scheduledDate"] <= end])

        async def meal_plans(method, url, data):
            return ok(
                method,
                url,
                [
                    {
                        "id": PLAN_ID,
                        "userId": "u",
                        "user": {"id": "u", "name": "Owner", "handle": None},
                        "collaboratorUsers": [],
                        "title": "Dinners",
                        "customMealOptions": self.meal_options,
                        "createdAt": "2026-12-01T00:00:00.000Z",
                        "updatedAt": "2026-12-01T00:00:00.000Z",
                        "_count": {"items": len(self.meals)},
                    }
                ],
            )

        async def create_meals(method, url, data):
            self.writes.append(("createMealPlanItems", data))
            for item in data["items"]:
                self.add_meal(
                    item["title"], item["scheduledDate"], item["meal"], recipeId=item["recipeId"], notes=item["notes"]
                )
            return ok(method, url)

        async def update_meals(method, url, data):
            self.writes.append(("updateMealPlanItems", data))
            for change in data["items"]:
                item = self.meals[change["id"]]
                item.update({k: v for k, v in change.items() if k != "id"})
                self.stamp(item)
            return ok(method, url)

        async def delete_meals(method, url, data):
            self.writes.append(("deleteMealPlanItems", data))
            for item_id in data["ids"]:
                self.meals.pop(item_id, None)
            return ok(method, url)

        async def shopping_lists(method, url, data):
            return ok(
                method,
                url,
                [
                    {
                        "id": LIST_ID,
                        "userId": "u",
                        "user": {"id": "u", "name": "Owner", "handle": None},
                        "collaboratorUsers": [],
                        "title": "Groceries",
                        "categoryOrder": None,
                        "createdAt": "2026-12-01T00:00:00.000Z",
                        "updatedAt": "2026-12-01T00:00:00.000Z",
                        "_count": {"items": len(self.shopping)},
                    }
                ],
            )

        aioclient_mock.get(f"{SHOP}/getShoppingLists", side_effect=shopping_lists)
        aioclient_mock.get(f"{SHOP}/getShoppingListItems", side_effect=shopping_items)
        aioclient_mock.post(f"{SHOP}/createShoppingListItems", side_effect=create_shopping)
        aioclient_mock.post(f"{SHOP}/updateShoppingListItems", side_effect=update_shopping)
        aioclient_mock.post(f"{SHOP}/deleteShoppingListItems", side_effect=delete_shopping)
        aioclient_mock.get(f"{MEALS}/getMealPlans", side_effect=meal_plans)
        aioclient_mock.get(f"{MEALS}/getMealPlanItemsByDateRange", side_effect=meal_items)
        aioclient_mock.post(f"{MEALS}/createMealPlanItems", side_effect=create_meals)
        aioclient_mock.post(f"{MEALS}/updateMealPlanItems", side_effect=update_meals)
        aioclient_mock.post(f"{MEALS}/deleteMealPlanItems", side_effect=delete_meals)


@pytest.fixture
def fake(aioclient_mock: AiohttpClientMocker) -> FakeLists:
    fake = FakeLists()
    mock_server(aioclient_mock, shopping=False)
    fake.install(aioclient_mock)
    return fake


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _entry_with_options(config_entry: MockConfigEntry, **options: Any) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data=config_entry.data,
        options=options,
    )


@pytest.fixture
async def loaded(hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry) -> MockConfigEntry:
    return await _setup(hass, config_entry)


def gateway(entry: MockConfigEntry):
    return entry.runtime_data.gateway


def journal(entry: MockConfigEntry):
    return entry.runtime_data.journal


# Permissions


async def test_admin_may_write_by_default(hass: HomeAssistant, loaded, fake: FakeLists, hass_admin_user) -> None:
    result = await gateway(loaded).async_add(
        KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], Context(user_id=hass_admin_user.id)
    )
    assert [fake.shopping[i]["title"] for i in result["created_ids"]] == ["Milk"]


async def test_non_admin_denied_by_default(hass: HomeAssistant, loaded, fake: FakeLists, hass_read_only_user) -> None:
    with pytest.raises(NotAllowed):
        await gateway(loaded).async_add(
            KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], Context(user_id=hass_read_only_user.id)
        )
    assert fake.writes == []
    entry = journal(loaded).entries(1)[0]
    assert (entry["result"], entry["user_id"]) == (RESULT_DENIED, hass_read_only_user.id)


async def test_allowlist_is_per_kind(
    hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry, hass_read_only_user, hass_admin_user
) -> None:
    entry = await _setup(
        hass, _entry_with_options(config_entry, **{CONF_SHOPPING_LIST_WRITERS: [hass_read_only_user.id]})
    )
    reader = Context(user_id=hass_read_only_user.id)
    await gateway(entry).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], reader)
    with pytest.raises(NotAllowed):
        # Meal plans still default to admins only.
        await gateway(entry).async_add(
            KIND_MEAL_PLAN, PLAN_ID, [{"title": "Soup", "date": "2026-12-02", "meal": "dinner"}], reader
        )
    with pytest.raises(NotAllowed):
        # Once a list is saved, admins not on it are excluded too.
        await gateway(entry).async_add(
            KIND_SHOPPING_LIST, LIST_ID, [{"title": "Eggs"}], Context(user_id=hass_admin_user.id)
        )


async def test_automations(hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry) -> None:
    entry = await _setup(hass, config_entry)
    await gateway(entry).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], Context())
    await hass.config_entries.async_unload(entry.entry_id)

    blocked = await _setup(hass, _entry_with_options(config_entry, **{CONF_ALLOW_AUTOMATIONS: False}))
    with pytest.raises(NotAllowed):
        await gateway(blocked).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": "Eggs"}], None)


# Writes


async def test_add_journals_and_fires_event(hass: HomeAssistant, loaded, fake: FakeLists, hass_admin_user) -> None:
    events = async_capture_events(hass, EVENT_SHOPPING_LIST_CHANGED)
    ctx = Context(user_id=hass_admin_user.id)
    result = await gateway(loaded).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk", "category": "Dairy"}], ctx)
    ids = result["created_ids"]
    await hass.async_block_till_done()

    name, body = fake.writes[0]
    assert name == "createShoppingListItems"
    assert body["items"] == [{"title": "Milk", "recipeId": None, "categoryTitle": "Dairy"}]
    assert loaded.runtime_data.echoes.is_echo(body["reference"])

    entry = journal(loaded).entries(1)[0]
    assert entry["result"] == RESULT_DONE and entry["action"] == "add"
    assert entry["id"] == result["journal_id"]
    assert entry["user_name"] == hass_admin_user.name
    assert list(entry["after"]) == ids

    assert len(events) == 1
    data = events[0].data
    assert (data["origin"], data["action"], data["container_id"]) == ("ha", "add", LIST_ID)
    assert [i["title"] for i in data["added"]] == ["Milk"]
    assert events[0].context is ctx
    assert TOKEN not in json.dumps(data) and TOKEN not in json.dumps(entry)


async def test_update_sends_only_changed_fields(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_shopping("Milk", categoryTitle="Dairy")
    await gateway(loaded).async_update(KIND_SHOPPING_LIST, LIST_ID, {item_id: {"completed": True}}, None)
    assert fake.writes[-1][1]["items"] == [{"id": item_id, "completed": True}]
    assert fake.shopping[item_id]["categoryTitle"] == "Dairy"
    entry = journal(loaded).entries(1)[0]
    assert entry["fields"] == {item_id: ["completed"]}
    assert entry["before"][item_id]["completed"] is False and entry["after"][item_id]["completed"] is True


async def test_conflict_refuses_and_writes_nothing(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_shopping("Milk")
    seen = fake.shopping[item_id]["updatedAt"]
    fake.stamp(fake.shopping[item_id])  # someone else changed it
    with pytest.raises(Conflict):
        await gateway(loaded).async_update(
            KIND_SHOPPING_LIST, LIST_ID, {item_id: {"title": "Oat milk"}}, None, expected={item_id: seen}
        )
    with pytest.raises(Conflict):
        await gateway(loaded).async_delete(KIND_SHOPPING_LIST, LIST_ID, ["00000000-0000-4000-8000-0000000000ff"], None)
    assert fake.writes == []
    assert [e["result"] for e in journal(loaded).entries(2)] == [RESULT_REFUSED, RESULT_REFUSED]


async def test_meal_plan_update_sends_whole_item(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_meal("Soup", "2026-12-02", "dinner", notes="Double it")
    events = async_capture_events(hass, EVENT_MEAL_PLAN_CHANGED)
    await gateway(loaded).async_update(KIND_MEAL_PLAN, PLAN_ID, {item_id: {"date": "2026-12-03"}}, None)
    sent = fake.writes[-1][1]["items"][0]
    assert sent == {
        "id": item_id,
        "title": "Soup",
        "scheduledDate": "2026-12-03",
        "meal": "dinner",
        "recipeId": None,
        "notes": "Double it",
    }
    await hass.async_block_till_done()
    assert events[0].data["changed"][0]["after"]["date"] == "2026-12-03"


# Undo


async def test_undo_add(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    await gateway(loaded).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}, {"title": "Eggs"}], None)
    undo = await gateway(loaded).async_undo(None, None)
    assert fake.shopping == {}
    assert undo["action"] == "undo"
    original = journal(loaded).get(undo["undo_of"])
    assert (original["result"], original["undone_by"]) == (RESULT_UNDONE, undo["id"])


async def test_undo_delete_recreates(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_shopping("Milk", completed=True, categoryTitle="Dairy")
    await gateway(loaded).async_delete(KIND_SHOPPING_LIST, LIST_ID, [item_id], None)
    assert fake.shopping == {}
    await gateway(loaded).async_undo(None, None)
    (restored,) = fake.shopping.values()
    assert (restored["title"], restored["completed"], restored["categoryTitle"]) == ("Milk", True, "Dairy")


async def test_undo_update_restores_only_changed_fields(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_shopping("Milk", categoryTitle="Dairy")
    await gateway(loaded).async_update(KIND_SHOPPING_LIST, LIST_ID, {item_id: {"title": "Oat milk"}}, None)
    await gateway(loaded).async_undo(None, None)
    assert fake.writes[-1][1]["items"] == [{"id": item_id, "title": "Milk"}]
    assert fake.shopping[item_id]["title"] == "Milk"


async def test_undo_refused_after_outside_change(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_shopping("Milk")
    await gateway(loaded).async_update(KIND_SHOPPING_LIST, LIST_ID, {item_id: {"title": "Oat milk"}}, None)
    fake.shopping[item_id]["completed"] = True
    fake.stamp(fake.shopping[item_id])  # changed in RecipeSage's app since
    writes = len(fake.writes)
    with pytest.raises(Conflict):
        await gateway(loaded).async_undo(None, None)
    assert len(fake.writes) == writes
    assert fake.shopping[item_id]["title"] == "Oat milk"


async def test_undo_meal_plan_move(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item_id = fake.add_meal("Soup", "2026-12-02", "dinner")
    await gateway(loaded).async_update(
        KIND_MEAL_PLAN, PLAN_ID, {item_id: {"date": "2026-12-05", "meal": "lunch"}}, None
    )
    await gateway(loaded).async_undo(None, None)
    assert (fake.meals[item_id]["scheduledDate"], fake.meals[item_id]["meal"]) == ("2026-12-02", "dinner")


async def test_undo_rules(hass: HomeAssistant, loaded, fake: FakeLists, hass_admin_user, hass_read_only_user) -> None:
    with pytest.raises(ServiceValidationError) as nothing:
        await gateway(loaded).async_undo(None, None)
    assert nothing.value.translation_key == "nothing_to_undo"

    await gateway(loaded).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], None)
    undo = await gateway(loaded).async_undo(None, None)
    with pytest.raises(ServiceValidationError) as twice:
        await gateway(loaded).async_undo(undo["undo_of"], None)
    assert twice.value.translation_key == "not_undoable"
    with pytest.raises(ServiceValidationError) as undo_undo:
        await gateway(loaded).async_undo(undo["id"], None)
    assert undo_undo.value.translation_key == "cannot_undo_undo"

    # "Last" means the caller's own last change, and undo needs the same permission.
    await gateway(loaded).async_add(
        KIND_SHOPPING_LIST, LIST_ID, [{"title": "Eggs"}], Context(user_id=hass_admin_user.id)
    )
    with pytest.raises(ServiceValidationError):
        await gateway(loaded).async_undo(None, Context(user_id=hass_read_only_user.id))
    admin_change = journal(loaded).entries(1)[0]["id"]
    with pytest.raises(NotAllowed):
        await gateway(loaded).async_undo(admin_change, Context(user_id=hass_read_only_user.id))


# Services and card commands


async def test_services(hass: HomeAssistant, loaded, fake: FakeLists, hass_admin_user) -> None:
    await gateway(loaded).async_add(
        KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], Context(user_id=hass_admin_user.id)
    )
    log = await hass.services.async_call(DOMAIN, "get_audit_log", {}, blocking=True, return_response=True)
    assert log["entries"][0]["user_name"] == hass_admin_user.name
    response = await hass.services.async_call(
        DOMAIN, "undo", {}, blocking=True, return_response=True, context=Context(user_id=hass_admin_user.id)
    )
    assert response["action"] == "undo"
    assert fake.shopping == {}
    log = await hass.services.async_call(
        DOMAIN, "get_audit_log", {"kind": "meal_plan"}, blocking=True, return_response=True
    )
    assert log["entries"] == []


async def test_card_undo_runs_as_the_viewer(
    hass: HomeAssistant, loaded, fake: FakeLists, hass_ws_client, hass_read_only_access_token, hass_admin_user
) -> None:
    await gateway(loaded).async_add(
        KIND_SHOPPING_LIST, LIST_ID, [{"title": "Milk"}], Context(user_id=hass_admin_user.id)
    )
    change = journal(loaded).entries(1)[0]["id"]

    reader = await hass_ws_client(hass, hass_read_only_access_token)
    await reader.send_json({"id": 1, "type": f"{DOMAIN}/undo", "journal_id": change})
    response = await reader.receive_json()
    assert not response["success"]
    assert len(fake.shopping) == 1

    admin = await hass_ws_client(hass)
    await admin.send_json({"id": 1, "type": f"{DOMAIN}/audit/list"})
    entries = (await admin.receive_json())["result"]["entries"]
    assert [e["result"] for e in entries[:2]] == [RESULT_DENIED, RESULT_DONE]
    await admin.send_json({"id": 2, "type": f"{DOMAIN}/undo", "journal_id": change})
    assert (await admin.receive_json())["success"]
    assert fake.shopping == {}


# Journal storage


async def test_journal_survives_reload_and_is_capped(
    hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry, hass_storage
) -> None:
    entry = await _setup(hass, _entry_with_options(config_entry, **{CONF_AUDIT_MAX_ENTRIES: 2}))
    for title in ("A", "B", "C"):
        await gateway(entry).async_add(KIND_SHOPPING_LIST, LIST_ID, [{"title": title}], None)
    assert len(journal(entry).entries(10)) == 2
    await flush_store(journal(entry)._store)
    assert TOKEN not in json.dumps(hass_storage[f"{DOMAIN}.audit.{entry.entry_id}"])

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    titles = [next(iter(e["after"].values()))["title"] for e in journal(entry).entries(10)]
    assert titles == ["C", "B"]

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}.audit.{entry.entry_id}" not in hass_storage


# Realtime


async def test_realtime_dispatch_and_echoes(hass: HomeAssistant) -> None:
    echoes = EchoTracker()
    echoes.add("mine")
    listener = RealtimeListener(hass, "e1", lambda: None, echoes)  # type: ignore[arg-type]
    shopping: list[tuple[str, bool]] = []
    meals: list[tuple[str, bool]] = []
    # Callbacks run in order on the event loop (plain lambdas would run as executor jobs, in any order).
    async_dispatcher_connect(hass, SIGNAL_SHOPPING_LIST_UPDATED.format("e1"), callback(lambda *a: shopping.append(a)))
    async_dispatcher_connect(hass, SIGNAL_MEAL_PLAN_UPDATED.format("e1"), callback(lambda *a: meals.append(a)))

    listener.handle(
        json.dumps({"type": "shoppinglist:updated", "data": {"shoppingListId": LIST_ID, "reference": "mine"}})
    )
    listener.handle(
        json.dumps({"type": "shoppinglist:updated", "data": {"shoppingListId": LIST_ID, "reference": "theirs"}})
    )
    listener.handle(json.dumps({"type": "mealplan:updated", "data": {"mealPlanId": PLAN_ID, "reference": "theirs"}}))
    listener.handle("not json")
    listener.handle(json.dumps({"type": "job:updated", "data": {"jobId": "x"}}))
    await hass.async_block_till_done()
    assert shopping == [(LIST_ID, True), (LIST_ID, False)]
    assert meals == [(PLAN_ID, False)]


@pytest.mark.realtime
async def test_realtime_reconnects_and_never_logs_url(hass: HomeAssistant, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    attempts = 0
    received: list[Any] = []
    async_dispatcher_connect(hass, SIGNAL_SHOPPING_LIST_UPDATED.format("e1"), lambda *a: received.append(a))

    class FakeWs:
        def __aiter__(self):
            async def gen():
                yield aiohttp.WSMessage(
                    aiohttp.WSMsgType.TEXT,
                    json.dumps({"type": "shoppinglist:updated", "data": {"shoppingListId": LIST_ID}}),
                    None,
                )

            return gen()

    @asynccontextmanager
    async def connect():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise aiohttp.WSServerHandshakeError(
                request_info=None,
                history=(),
                status=401,
                message=f"wss://example.com/grip/ws?token={TOKEN}",  # type: ignore[arg-type]
            )
        if attempts == 2:
            raise aiohttp.ClientConnectionError(f"failed wss://example.com/grip/ws?token={TOKEN}")
        yield FakeWs()

    auth_errors: list[bool] = []
    listener = RealtimeListener(hass, "e1", connect, EchoTracker(), on_auth_error=lambda: auth_errors.append(True))

    async def no_wait(_delay: float) -> None:
        await asyncio.sleep(0)

    listener._sleep = no_wait
    listener.start()
    for _ in range(200):
        await asyncio.sleep(0)
        if received:
            break
    await listener.stop()
    assert attempts >= 3
    assert auth_errors == [True]
    assert received[0] == (LIST_ID, False)
    assert TOKEN not in caplog.text


def test_realtime_connector_puts_token_in_query_only() -> None:
    class Session:
        def ws_connect(self, url, **kwargs):
            return url

    url = RealtimeListener.connector(Session(), "wss://recipes.example.com/grip/ws", TOKEN)()  # type: ignore[arg-type]
    assert str(url) == f"wss://recipes.example.com/grip/ws?token={TOKEN}"


# Helpers


def test_diff_items() -> None:
    before = {"a": {"title": "Milk"}, "b": {"title": "Eggs"}}
    after = {"a": {"title": "Oat milk"}, "c": {"title": "Bread"}}
    assert diff_items(before, after) == {
        "added": [{"id": "c", "title": "Bread"}],
        "removed": [{"id": "b", "title": "Eggs"}],
        "changed": [{"id": "a", "before": {"title": "Milk"}, "after": {"title": "Oat milk"}}],
    }


def test_logbook_message() -> None:
    assert describe_change({"kind": "shopping_list", "origin": "ha", "added": [{"title": t} for t in "ABCDE"]}) == (
        "shopping list: added A, B, C and 2 more"
    )
    assert (
        describe_change({"kind": "meal_plan", "origin": "external", "action": "sync", "removed": [{"title": "Soup"}]})
        == "meal plan: removed Soup (outside Home Assistant)"
    )
    assert describe_change({"kind": "shopping_list", "action": "undo", "added": [{"title": "Milk"}]}).endswith("(undo)")
