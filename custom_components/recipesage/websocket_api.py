"""Websocket commands the Lovelace card uses (docs/decisions/0005).

The card talks only to these commands, never to RecipeSage. Nothing here
returns tokens, URLs or email addresses; entry titles default to the
RecipeSage profile name. Changes go through the write gateway like everything else.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import voluptuous as vol

from .api import RecipeSageError
from .const import DOMAIN
from .coordinator import RecipeSageConfigEntry
from .services import loaded_entry, present_journal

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
