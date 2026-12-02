"""Websocket commands the Lovelace card uses (docs/decisions/0005).

The card talks only to these commands, never to RecipeSage. Nothing here
returns tokens, URLs or email addresses; entry titles default to the
RecipeSage profile name. Changes go through the write gateway like everything else.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import voluptuous as vol

from .api import RecipeSageError
from .const import DOMAIN, KIND_MEAL_PLAN, KIND_SHOPPING_LIST
from .coordinator import RecipeSageConfigEntry
from .gateway import meal_plan_window
from .meal_plans import meal_label
from .models import MealPlanItem, ShoppingListItem
from .services import loaded_entry, present_journal
from .shopping import display_category

SOURCE_MINE = "mine"
MAX_LIST_RESULTS = 500


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_accounts)
    websocket_api.async_register_command(hass, ws_recipe_sources)
    websocket_api.async_register_command(hass, ws_recipe_list)
    websocket_api.async_register_command(hass, ws_recipe_get)
    websocket_api.async_register_command(hass, ws_audit_list)
    websocket_api.async_register_command(hass, ws_undo)
    websocket_api.async_register_command(hass, ws_shopping_lists)
    websocket_api.async_register_command(hass, ws_shopping_subscribe)
    websocket_api.async_register_command(hass, ws_shopping_add)
    websocket_api.async_register_command(hass, ws_shopping_update)
    websocket_api.async_register_command(hass, ws_shopping_delete)
    websocket_api.async_register_command(hass, ws_meal_plans)
    websocket_api.async_register_command(hass, ws_meal_plan_subscribe)
    websocket_api.async_register_command(hass, ws_meal_plan_add)
    websocket_api.async_register_command(hass, ws_meal_plan_update)
    websocket_api.async_register_command(hass, ws_meal_plan_delete)
    websocket_api.async_register_command(hass, ws_meal_plan_reorder)


def _entry(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> RecipeSageConfigEntry | None:
    try:
        return loaded_entry(hass, msg.get("entry_id"))
    except ServiceValidationError:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "RecipeSage account not found or not loaded")
        return None


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/accounts"})
@callback
def ws_accounts(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """List the configured RecipeSage accounts and whether each is working."""
    connection.send_result(
        msg["id"],
        [
            {"entry_id": entry.entry_id, "title": entry.title, "loaded": entry.state is ConfigEntryState.LOADED}
            for entry in hass.config_entries.async_entries(DOMAIN)
        ],
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/recipes/sources", vol.Optional("entry_id"): str})
@callback
def ws_recipe_sources(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Where recipes can come from: the account's own labels, and its friends."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    book = entry.runtime_data.recipes.data
    connection.send_result(
        msg["id"],
        {
            "entry_id": entry.entry_id,
            "labels": book.labels,
            "friends": [{"id": friend.id, "name": friend.name} for friend in book.friends],
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/recipes/list",
        vol.Optional("entry_id"): str,
        vol.Optional("source", default=SOURCE_MINE): str,
        vol.Optional("label"): str,
        vol.Optional("query"): str,
    }
)
@websocket_api.async_response
async def ws_recipe_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Recipe summaries for the card: the account's own, or a friend's, filtered by label and title."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    coordinator = entry.runtime_data.recipes
    source = msg["source"]
    if source == SOURCE_MINE:
        recipes = coordinator.data.recipes
    elif coordinator.data.friend(source) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Not a friend of this account")
        return
    else:
        try:
            recipes = await coordinator.async_get_friend_recipes(source)
        except RecipeSageError as err:
            connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
            return
    if label := msg.get("label"):
        recipes = [recipe for recipe in recipes if label in recipe.labels]
    if query := msg.get("query", "").strip().casefold():
        recipes = [recipe for recipe in recipes if query in recipe.title.casefold()]
    connection.send_result(
        msg["id"],
        {
            "total": len(recipes),
            "recipes": [recipe.as_dict() for recipe in recipes[:MAX_LIST_RESULTS]],
        },
    )


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/recipes/get", vol.Optional("entry_id"): str, vol.Required("recipe_id"): str}
)
@websocket_api.async_response
async def ws_recipe_get(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """One full recipe, with ingredients and directions as lists."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    try:
        recipe = await entry.runtime_data.client.get_recipe(msg["recipe_id"])
    except RecipeSageError as err:
        connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        return
    connection.send_result(msg["id"], recipe.as_dict())


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/audit/list",
        vol.Optional("entry_id"): str,
        vol.Optional("limit", default=50): vol.All(int, vol.Range(min=1, max=1000)),
    }
)
@websocket_api.async_response
async def ws_audit_list(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Recent changes made through Home Assistant, newest first."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    entries = entry.runtime_data.journal.entries(msg["limit"])
    connection.send_result(msg["id"], {"entries": await present_journal(hass, entries)})


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/undo", vol.Optional("entry_id"): str, vol.Optional("journal_id"): str}
)
@websocket_api.async_response
async def ws_undo(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Undo a change, as the HA user of this connection (so permissions apply)."""
    if (entry := _entry(hass, connection, msg)) is None:
        return
    try:
        journal = await entry.runtime_data.gateway.async_undo(
            msg.get("journal_id"), Context(user_id=connection.user.id)
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        return
    connection.send_result(msg["id"], (await present_journal(hass, [journal]))[0])


# Shopping lists (phase 4)


def _item(entry: RecipeSageConfigEntry, item: ShoppingListItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "title": item.title,
        "completed": item.completed,
        "category": display_category(item.category),
        "created_by": item.created_by,
        "last_edited_by": entry.runtime_data.journal.last_editor(item.id),
        "updated_at": item.updated_at,
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/shopping/lists"})
@callback
def ws_shopping_lists(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Every shopping list of every loaded account. A list shared between accounts appears once per account."""
    result = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED or entry.runtime_data.shopping is None:
            continue
        for lst in entry.runtime_data.shopping.data.containers.values():
            result.append({"entry_id": entry.entry_id, "account": entry.title, "list_id": lst.id, "title": lst.title})
    connection.send_result(msg["id"], result)


def _shopping(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> RecipeSageConfigEntry | None:
    if (entry := _entry(hass, connection, msg)) is None:
        return None
    coordinator = entry.runtime_data.shopping
    if coordinator is None or msg["list_id"] not in coordinator.data.containers:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Shopping list not found for this account")
        return None
    return entry


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/shopping/subscribe", vol.Optional("entry_id"): str, vol.Required("list_id"): str}
)
@callback
def ws_shopping_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """The list's items now, and again whenever they change."""
    if (entry := _shopping(hass, connection, msg)) is None:
        return
    coordinator = entry.runtime_data.shopping
    assert coordinator is not None
    list_id = msg["list_id"]

    @callback
    def send() -> None:
        items = [_item(entry, item) for item in coordinator.ordered_items(list_id)]
        connection.send_message(websocket_api.event_message(msg["id"], {"items": items}))

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(send)
    connection.send_result(msg["id"])
    send()


async def _write(connection: websocket_api.ActiveConnection, msg: dict[str, Any], write) -> None:
    try:
        result = await write(Context(user_id=connection.user.id))
    except HomeAssistantError as err:
        connection.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        return
    connection.send_result(msg["id"], result)


SHOPPING_TITLE = vol.All(str, vol.Length(min=1, max=254))


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/shopping/add",
        vol.Optional("entry_id"): str,
        vol.Required("list_id"): str,
        # One item (`title`) or several at once (`titles`, e.g. a recipe's ingredients): one change, one undo.
        vol.Exclusive("title", "titles"): SHOPPING_TITLE,
        vol.Exclusive("titles", "titles"): vol.All([SHOPPING_TITLE], vol.Length(min=1, max=100)),
        vol.Optional("category"): vol.All(str, vol.Length(min=1)),
        vol.Optional("recipe_id"): vol.Any(None, str),
    }
)
@websocket_api.async_response
async def ws_shopping_add(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Add one item, or several (all linked to `recipe_id` if given) as one change."""
    titles = msg.get("titles") or ([msg["title"]] if "title" in msg else [])
    if not titles:
        connection.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "Give a title or titles")
        return
    if (entry := _shopping(hass, connection, msg)) is None:
        return
    category = {"category": msg["category"]} if "category" in msg else {}
    items = [{"title": title, "recipe_id": msg.get("recipe_id"), **category} for title in titles]
    await _write(
        connection,
        msg,
        lambda ctx: entry.runtime_data.gateway.async_add(KIND_SHOPPING_LIST, msg["list_id"], items, ctx),
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/shopping/update",
        vol.Optional("entry_id"): str,
        vol.Required("list_id"): str,
        vol.Required("item_id"): str,
        vol.Required("updated_at"): str,
        vol.Optional("title"): vol.All(str, vol.Length(min=1, max=254)),
        vol.Optional("completed"): bool,
        vol.Optional("category"): vol.All(str, vol.Length(min=1)),
    }
)
@websocket_api.async_response
async def ws_shopping_update(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change one item. `updated_at` is the version the card showed, for the conflict check."""
    if (entry := _shopping(hass, connection, msg)) is None:
        return
    changes = {k: msg[k] for k in ("title", "completed", "category") if k in msg}
    await _write(
        connection,
        msg,
        lambda ctx: entry.runtime_data.gateway.async_update(
            KIND_SHOPPING_LIST, msg["list_id"], {msg["item_id"]: changes}, ctx, {msg["item_id"]: msg["updated_at"]}
        ),
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/shopping/delete",
        vol.Optional("entry_id"): str,
        vol.Required("list_id"): str,
        vol.Required("items"): {str: str},
    }
)
@websocket_api.async_response
async def ws_shopping_delete(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove items. `items` maps item ID to the `updated_at` the card showed."""
    if (entry := _shopping(hass, connection, msg)) is None:
        return
    await _write(
        connection,
        msg,
        lambda ctx: entry.runtime_data.gateway.async_delete(
            KIND_SHOPPING_LIST, msg["list_id"], list(msg["items"]), ctx, msg["items"]
        ),
    )


# Meal plans (phase 5)

DATE = vol.All(str, vol.Match(r"^\d{4}-\d{2}-\d{2}$"), lambda v: date.fromisoformat(v).isoformat())
MEAL = vol.All(str, vol.Length(min=1, max=254))
TITLE = vol.All(str, vol.Length(min=1, max=254))
NOTES = vol.All(str, vol.Length(max=10000))


def _meal_item(entry: RecipeSageConfigEntry, item: MealPlanItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "title": item.title,
        "date": item.date,
        "meal": item.meal,
        "recipe_id": item.recipe_id,
        "recipe_title": item.recipe_title,
        "notes": item.notes,
        "created_by": item.created_by,
        "last_edited_by": entry.runtime_data.journal.last_editor(item.id),
        "updated_at": item.updated_at,
    }


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/meal_plan/plans"})
@callback
def ws_meal_plans(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Every meal plan of every loaded account. A plan shared between accounts appears once per account."""
    result = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED or entry.runtime_data.meal_plans is None:
            continue
        for plan in entry.runtime_data.meal_plans.data.containers.values():
            result.append(
                {
                    "entry_id": entry.entry_id,
                    "account": entry.title,
                    "plan_id": plan.id,
                    "title": plan.title,
                    "meals": [{"value": m, "label": meal_label(m)} for m in plan.meal_options],
                }
            )
    connection.send_result(msg["id"], result)


def _meal_plan(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> RecipeSageConfigEntry | None:
    if (entry := _entry(hass, connection, msg)) is None:
        return None
    coordinator = entry.runtime_data.meal_plans
    if coordinator is None or msg["plan_id"] not in coordinator.data.containers:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Meal plan not found for this account")
        return None
    return entry


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meal_plan/subscribe",
        vol.Optional("entry_id"): str,
        vol.Required("plan_id"): str,
        vol.Required("start"): DATE,
        vol.Required("end"): DATE,
    }
)
@callback
def ws_meal_plan_subscribe(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Items between `start` and `end` (inclusive) now, and again whenever they change.

    Also says which dates the integration mirrors (`window`); the card doesn't go outside it.
    """
    if (entry := _meal_plan(hass, connection, msg)) is None:
        return
    coordinator = entry.runtime_data.meal_plans
    assert coordinator is not None
    plan_id = msg["plan_id"]

    @callback
    def send() -> None:
        first, last = meal_plan_window()
        items = [_meal_item(entry, i) for i in coordinator.ordered_items(plan_id, msg["start"], msg["end"])]
        connection.send_message(
            websocket_api.event_message(
                msg["id"], {"items": items, "window": {"start": first.isoformat(), "end": last.isoformat()}}
            )
        )

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(send)
    connection.send_result(msg["id"])
    send()


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meal_plan/add",
        vol.Optional("entry_id"): str,
        vol.Required("plan_id"): str,
        vol.Required("date"): DATE,
        vol.Required("meal"): MEAL,
        vol.Required("title"): TITLE,
        vol.Optional("recipe_id"): vol.Any(None, str),
        vol.Optional("notes"): NOTES,
    }
)
@websocket_api.async_response
async def ws_meal_plan_add(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if (entry := _meal_plan(hass, connection, msg)) is None:
        return
    runtime = entry.runtime_data
    assert runtime.meal_plans is not None

    async def write(ctx: Context) -> dict[str, Any]:
        meal = runtime.meal_plans.check_meal(msg["plan_id"], msg["meal"])
        item = {
            "title": msg["title"],
            "date": msg["date"],
            "meal": meal,
            "recipe_id": msg.get("recipe_id"),
            "notes": msg.get("notes", ""),
        }
        return await runtime.gateway.async_add(KIND_MEAL_PLAN, msg["plan_id"], [item], ctx)

    await _write(connection, msg, write)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meal_plan/update",
        vol.Optional("entry_id"): str,
        vol.Required("plan_id"): str,
        vol.Required("item_id"): str,
        vol.Required("updated_at"): str,
        vol.Optional("date"): DATE,
        vol.Optional("meal"): MEAL,
        vol.Optional("title"): TITLE,
        vol.Optional("notes"): NOTES,
    }
)
@websocket_api.async_response
async def ws_meal_plan_update(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Move or edit one item. `updated_at` is the version the card showed, for the conflict check."""
    if (entry := _meal_plan(hass, connection, msg)) is None:
        return
    runtime = entry.runtime_data
    assert runtime.meal_plans is not None

    async def write(ctx: Context) -> dict[str, Any]:
        changes = {k: msg[k] for k in ("date", "title", "notes") if k in msg}
        if "meal" in msg:
            changes["meal"] = runtime.meal_plans.check_meal(msg["plan_id"], msg["meal"])
        return await runtime.gateway.async_update(
            KIND_MEAL_PLAN, msg["plan_id"], {msg["item_id"]: changes}, ctx, {msg["item_id"]: msg["updated_at"]}
        )

    await _write(connection, msg, write)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meal_plan/delete",
        vol.Optional("entry_id"): str,
        vol.Required("plan_id"): str,
        vol.Required("items"): {str: str},
    }
)
@websocket_api.async_response
async def ws_meal_plan_delete(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove items. `items` maps item ID to the `updated_at` the card showed."""
    if (entry := _meal_plan(hass, connection, msg)) is None:
        return
    await _write(
        connection,
        msg,
        lambda ctx: entry.runtime_data.gateway.async_delete(
            KIND_MEAL_PLAN, msg["plan_id"], list(msg["items"]), ctx, msg["items"]
        ),
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/meal_plan/reorder",
        vol.Optional("entry_id"): str,
        vol.Required("plan_id"): str,
        vol.Required("date"): DATE,
        vol.Required("meal"): MEAL,
        vol.Required("item_ids"): [str],
    }
)
@websocket_api.async_response
async def ws_meal_plan_reorder(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Order items within one day and meal. Kept in Home Assistant only, and not in the change history."""
    if (entry := _meal_plan(hass, connection, msg)) is None:
        return
    runtime = entry.runtime_data
    assert runtime.meal_plans is not None

    async def write(ctx: Context) -> dict[str, Any]:
        await runtime.gateway.async_check_allowed(KIND_MEAL_PLAN, ctx)
        runtime.meal_plans.reorder(msg["plan_id"], msg["date"], msg["meal"], msg["item_ids"])
        return {"journal_id": None}

    await _write(connection, msg, write)
