"""Websocket commands the Lovelace card uses (docs/decisions/0005).

The card talks only to these commands, never to RecipeSage. Nothing here
returns tokens, URLs or email addresses; entry titles
default to the RecipeSage profile name.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import DOMAIN


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_accounts)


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
