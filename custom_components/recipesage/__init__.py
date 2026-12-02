"""RecipeSage integration for Home Assistant."""

from __future__ import annotations

import logging
from pathlib import Path

import aiohttp
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import RecipeSageClient, RecipeSageError, websocket_url
from .audit import AuditJournal
from .const import (
    CARD_FILENAME,
    CARD_URL,
    CONF_AUDIT_MAX_ENTRIES,
    CONF_AUDIT_RETENTION_DAYS,
    DEFAULT_AUDIT_MAX_ENTRIES,
    DEFAULT_AUDIT_RETENTION_DAYS,
    DOMAIN,
    KIND_SHOPPING_LIST,
    VERSION,
)
from .coordinator import RecipeBookCoordinator, RecipeSageConfigEntry, RecipeSageCoordinator, RecipeSageRuntime
from .gateway import EchoTracker, WriteGateway
from .realtime import RealtimeListener
from .services import async_register_services
from .shopping import ShoppingListCoordinator
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
SHOPPING_LISTS_PATH = "/compat/v2/shoppingLists/getShoppingLists"
PLATFORMS = [Platform.SELECT, Platform.TODO]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the Lovelace card and register the card's websocket commands."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(Path(__file__).parent / "www" / CARD_FILENAME), cache_headers=True)]
    )
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url

        # The version in the URL makes browsers fetch the new card after an upgrade.
        add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    async_register_websocket_commands(hass)
    async_register_services(hass)
    return True


def _session(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> aiohttp.ClientSession:
    return async_get_clientsession(hass, verify_ssl=entry.data.get(CONF_VERIFY_SSL, True))


def _client(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> RecipeSageClient:
    return RecipeSageClient(_session(hass, entry), entry.data[CONF_URL], entry.data[CONF_TOKEN])


def _journal(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> AuditJournal:
    return AuditJournal(
        hass,
        entry.entry_id,
        int(entry.options.get(CONF_AUDIT_MAX_ENTRIES, DEFAULT_AUDIT_MAX_ENTRIES)),
        int(entry.options.get(CONF_AUDIT_RETENTION_DAYS, DEFAULT_AUDIT_RETENTION_DAYS)),
    )


async def async_setup_entry(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> bool:
    """Set up one RecipeSage account."""
    client = _client(hass, entry)
    session = RecipeSageCoordinator(hass, entry, client)
    await session.async_config_entry_first_refresh()
    recipes = RecipeBookCoordinator(hass, entry, client)
    await recipes.async_config_entry_first_refresh()

    journal = _journal(hass, entry)
    await journal.async_load()
    echoes = EchoTracker()
    realtime = RealtimeListener(
        hass,
        entry.entry_id,
        RealtimeListener.connector(_session(hass, entry), websocket_url(entry.data[CONF_URL]), entry.data[CONF_TOKEN]),
        echoes,
        on_auth_error=lambda: hass.async_create_task(session.async_request_refresh()),
    )
    gateway = WriteGateway(hass, entry, client, journal, echoes)
    entry.runtime_data = RecipeSageRuntime(
        client=client,
        session=session,
        recipes=recipes,
        journal=journal,
        echoes=echoes,
        gateway=gateway,
        realtime=realtime,
        shopping=None,
    )
    if session.supports(SHOPPING_LISTS_PATH):
        shopping = ShoppingListCoordinator(hass, entry, client)
        await shopping.async_setup()
        await shopping.async_config_entry_first_refresh()
        gateway.register_sync(KIND_SHOPPING_LIST, shopping)
        entry.runtime_data.shopping = shopping
    else:
        _LOGGER.warning("This RecipeSage server has no shopping list API; shopping lists are turned off")
    realtime.start()
    entry.async_on_unload(realtime.stop)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_options_updated(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> None:
    """Pick-list choices changed: reload so entities match."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> bool:
    """Unload an account. The session stays valid so a reload needs no sign-in."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: RecipeSageConfigEntry) -> None:
    """End the RecipeSage session when the account is removed (best effort)."""
    try:
        await _client(hass, entry).logout()
    except RecipeSageError as err:
        _LOGGER.debug("Could not end the RecipeSage session on removal: %s", err)
    # The audit journal and HA-only list order belong to this account; remove them with it.
    await _journal(hass, entry).async_remove()
    await ShoppingListCoordinator(hass, entry, _client(hass, entry)).async_remove_store()
