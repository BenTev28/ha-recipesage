"""Diagnostics. Credentials and personal details are redacted (docs/decisions/0001)."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_EMAIL, CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant

from .api import HOSTED_API_HOST
from .const import CONF_FRIEND_LISTS, CONF_LABEL_LISTS, CONF_USER_ID
from .coordinator import RecipeSageConfigEntry
from .lists import ItemListCoordinator

TO_REDACT = {CONF_TOKEN, CONF_EMAIL, CONF_URL, CONF_USER_ID, CONF_LABEL_LISTS, CONF_FRIEND_LISTS, "title", "unique_id"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> dict[str, Any]:
    runtime = entry.runtime_data
    session = runtime.session.data
    book = runtime.recipes.data
    # Counts only: recipe, label and friend names are personal.
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "hosted": urlsplit(entry.data[CONF_URL]).hostname == HOSTED_API_HOST,
        "session_ok": runtime.session.last_update_success,
        "recipes_ok": runtime.recipes.last_update_success,
        "api_paths": sorted(session.api_paths) if session else None,
        "recipe_book": {
            "recipes": len(book.recipes),
            "labels": len(book.labels),
            "friends": len(book.friends),
            "friend_pick_lists": len(book.friend_recipes),
        }
        if book
        else None,
        "shopping_lists": _counts(runtime.shopping),
        "meal_plans": _counts(runtime.meal_plans),
        "realtime_connected": runtime.realtime.connected,
    }


def _counts(coordinator: ItemListCoordinator | None) -> dict[str, Any] | None:
    """How many lists (or plans) and items; never their names."""
    if coordinator is None or coordinator.data is None:
        return None
    return {
        "ok": coordinator.last_update_success,
        "count": len(coordinator.data.containers),
        "items": sum(len(items) for items in coordinator.data.items.values()),
    }
