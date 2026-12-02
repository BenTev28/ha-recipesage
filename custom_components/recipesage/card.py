"""Serving and registering the Lovelace card (docs/decisions/0005).

The card is registered as a dashboard resource, not added to HA's start
page with `add_extra_js_url`: browsers' service workers cache the start
page, so a card listed there stays stale (or missing) after an install or
upgrade until that cache clears. Resources are fetched each time a
dashboard loads, and the URL carries the version, so upgrades take effect
on the next reload.

Dashboards in YAML resource mode can't be written to; there the start-page
method is the fallback, and docs/usage.md explains adding the resource by hand.
"""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import CARD_FILENAME, CARD_URL, VERSION

_LOGGER = logging.getLogger(__name__)

CARD_RESOURCE_URL = f"{CARD_URL}?v={VERSION}"


def _ours(url: str) -> bool:
    return url.split("?", 1)[0] == CARD_URL


def _resources(hass: HomeAssistant):
    """The writable (storage-mode) dashboard resource collection, or None."""
    if "lovelace" not in hass.config.components:
        return None
    from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_STORAGE

    data = hass.data.get(LOVELACE_DATA)
    if data is None or data.resource_mode != MODE_STORAGE:
        return None
    return data.resources


async def async_setup_card(hass: HomeAssistant) -> None:
    """Serve the card file and make dashboards load it."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(Path(__file__).parent / "www" / CARD_FILENAME), cache_headers=True)]
    )
    resources = _resources(hass)
    if resources is None:
        if "frontend" in hass.config.components:
            from homeassistant.components.frontend import add_extra_js_url

            add_extra_js_url(hass, CARD_RESOURCE_URL)
        return

    await resources.async_get_info()  # loads the collection if it isn't yet
    ours = [item for item in resources.async_items() if _ours(item["url"])]
    if not ours:
        await resources.async_create_item({"res_type": "module", "url": CARD_RESOURCE_URL})
        _LOGGER.debug("Added the RecipeSage card as a dashboard resource")
        return
    first, *extra = ours
    if first["url"] != CARD_RESOURCE_URL or first.get("type") != "module":
        await resources.async_update_item(first["id"], {"res_type": "module", "url": CARD_RESOURCE_URL})
    for item in extra:
        await resources.async_delete_item(item["id"])


async def async_remove_card(hass: HomeAssistant) -> None:
    """Remove the card's dashboard resource (when the last account is removed)."""
    if (resources := _resources(hass)) is None:
        return
    await resources.async_get_info()
    for item in [item for item in resources.async_items() if _ours(item["url"])]:
        await resources.async_delete_item(item["id"])
