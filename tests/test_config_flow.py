"""Adding an account, and signing in again."""

from __future__ import annotations

import aiohttp
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.const import CONF_USER_ID, DOMAIN

from .conftest import API, EMAIL, HOST, NAME, NEW_TOKEN, OTHER_USER_ID, PASSWORD, SPEC, TOKEN, URL, USER_ID, mock_server

USER_INPUT = {"url": URL, "email": EMAIL, "password": PASSWORD, "verify_ssl": True}

pytestmark = pytest.mark.usefixtures("mock_setup_entry")


async def _start(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    return result


async def test_user_flow(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_server(aioclient_mock)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == NAME
    assert result["result"].unique_id == f"{HOST}:{USER_ID}"
    assert result["data"] == {"url": API, "verify_ssl": True, "email": EMAIL, CONF_USER_ID: USER_ID, "token": TOKEN}
    assert PASSWORD not in str(result["data"])


async def test_title_falls_back_without_profile_name(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{API}/compat/v2/users/login", json={"token": TOKEN, "userId": USER_ID, "email": EMAIL})
    aioclient_mock.get(f"{API}/compat/v2/users/getMe", json={"id": USER_ID, "name": "", "handle": None})
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["title"] == "RecipeSage"


@pytest.mark.parametrize(
    ("mock", "error"),
    [
        ({"status": 403}, "invalid_auth"),
        ({"status": 404}, "invalid_auth"),
        ({"status": 409}, "no_password"),
        ({"status": 429}, "rate_limited"),
        ({"status": 502}, "cannot_connect"),
        ({"exc": aiohttp.ClientConnectionError()}, "cannot_connect"),
        ({"status": 400}, "unknown"),
    ],
)
async def test_login_errors_then_recover(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, mock: dict, error: str
) -> None:
    aioclient_mock.get(f"{API}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{API}/compat/v2/users/login", **mock)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    aioclient_mock.clear_requests()
    mock_server(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_not_recipesage(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/openapi.json", status=404)
    aioclient_mock.get(f"{URL}/openapi.json", text="<html></html>")
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "not_recipesage"}


async def test_unreachable(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/openapi.json", exc=aiohttp.ClientConnectionError())
    aioclient_mock.get(f"{URL}/openapi.json", exc=aiohttp.ClientConnectionError())
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_password_not_echoed_back(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{API}/compat/v2/users/login", status=403)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert PASSWORD not in str(result["data_schema"].schema)
    assert PASSWORD not in repr(result)


async def test_already_configured(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    mock_server(aioclient_mock)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    # The session opened by this refused attempt is signed out again.
    assert any(call[1].path.endswith("/users/logout") for call in aioclient_mock.mock_calls)


async def test_reauth(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry) -> None:
    config_entry.add_to_hass(hass)
    mock_server(aioclient_mock, token=NEW_TOKEN)
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": PASSWORD})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data["token"] == NEW_TOKEN
    assert "password" not in config_entry.data


async def test_reauth_wrong_password_then_ok(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    aioclient_mock.get(f"{API}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{API}/compat/v2/users/login", status=403)
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": "wrong"})
    assert result["errors"] == {"base": "invalid_auth"}

    aioclient_mock.clear_requests()
    mock_server(aioclient_mock, token=NEW_TOKEN)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": PASSWORD})
    assert result["reason"] == "reauth_successful"


async def test_reauth_wrong_account(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    config_entry.add_to_hass(hass)
    mock_server(aioclient_mock, user_id=OTHER_USER_ID, token=NEW_TOKEN)
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"password": PASSWORD})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_account"
    assert config_entry.data["token"] == TOKEN
    logout = next(call for call in aioclient_mock.mock_calls if call[1].path.endswith("/users/logout"))
    assert logout[3]["Authorization"] == f"Bearer {NEW_TOKEN}"  # the other account's session, not ours


async def test_profile_name_failure_does_not_block_setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{API}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{API}/compat/v2/users/login", json={"token": TOKEN, "userId": USER_ID, "email": EMAIL})
    aioclient_mock.get(f"{API}/compat/v2/users/getMe", status=500)
    result = await _start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "RecipeSage"
