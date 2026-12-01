"""Diagnostics. Credentials and personal details are redacted (docs/decisions/0001)."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_EMAIL, CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant

from .api import HOSTED_API_HOST
from .const import CONF_USER_ID
from .coordinator import RecipeSageConfigEntry

TO_REDACT = {CONF_TOKEN, CONF_EMAIL, CONF_URL, CONF_USER_ID, "title", "unique_id"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "hosted": urlsplit(entry.data[CONF_URL]).hostname == HOSTED_API_HOST,
        "last_update_success": coordinator.last_update_success,
        "api_paths": sorted(data.api_paths) if data else None,
    }
