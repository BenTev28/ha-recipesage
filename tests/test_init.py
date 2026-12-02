"""Setting up, unloading and removing an account; the card and its websocket command."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.const import CARD_URL, DOMAIN

from .conftest import API, EMAIL, HOST, TOKEN, USER_ID, mock_server


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_component(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, DOMAIN, {})


async def test_setup_and_unload(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    mock_server(aioclient_mock)
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    coordinator = config_entry.runtime_data.session
    assert coordinator.supports("/compat/v2/shoppingLists/getShoppingLists")
    assert coordinator.supports("/compat/v2/mealPlans/getMealPlans")
    assert not coordinator.supports("/compat/v2/mealPlans/upsertMealPlanItems")

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED
    # Unloading keeps the session so a reload doesn't need the password.
    assert not any(call[1].path.endswith("/logout") for call in aioclient_mock.mock_calls)


async def test_expired_session_starts_reauth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    aioclient_mock.get(f"{API}/compat/v2/users/validateSession", status=401)
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


@pytest.mark.parametrize("status", [429, 503])
async def test_server_trouble_retries(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry, status: int
) -> None:
    aioclient_mock.get(f"{API}/compat/v2/users/validateSession", status=status)
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_remove_ends_session(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    mock_server(aioclient_mock)
    await _setup(hass, config_entry)
    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert any(call[1].path.endswith("/compat/v2/users/logout") for call in aioclient_mock.mock_calls)


async def test_remove_when_server_down(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    aioclient_mock.post(f"{API}/compat/v2/users/logout", status=502)
    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_get_entry(config_entry.entry_id) is None


async def test_token_never_logged(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    mock_server(aioclient_mock)
    await _setup(hass, config_entry)
    await config_entry.runtime_data.session.async_refresh()
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{API}/compat/v2/users/validateSession", status=401)
    await config_entry.runtime_data.session.async_refresh()
    await hass.async_block_till_done()
    assert TOKEN not in caplog.text


async def test_diagnostics_are_redacted(
    hass: HomeAssistant, hass_client, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    mock_server(aioclient_mock)
    assert await async_setup_component(hass, "diagnostics", {})
    await _setup(hass, config_entry)
    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, config_entry)
    text = str(diagnostics)
    for secret in (TOKEN, EMAIL, HOST, USER_ID):
        assert secret not in text
    assert diagnostics["hosted"] is False
    assert "/compat/v2/users/login" in diagnostics["api_paths"]
    assert diagnostics["recipe_book"] == {"recipes": 3, "labels": 3, "friends": 1, "friend_pick_lists": 0}
    for personal in ("Lentil soup", "Sam", "Baking"):
        assert personal not in text


async def test_card_is_served(hass: HomeAssistant, hass_client) -> None:
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    response = await client.get(CARD_URL)
    assert response.status == 200
    assert "recipesage-card" in await response.text()


async def test_accounts_command(
    hass: HomeAssistant, hass_ws_client, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    mock_server(aioclient_mock)
    await _setup(hass, config_entry)
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": f"{DOMAIN}/accounts"})
    response = await ws.receive_json()
    assert response["success"]
    assert response["result"] == [{"entry_id": config_entry.entry_id, "title": config_entry.title, "loaded": True}]
    for secret in (TOKEN, EMAIL, API):
        assert secret not in str(response)
