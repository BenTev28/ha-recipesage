"""The RecipeSage HTTP client."""

from __future__ import annotations

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.api import (
    ApiError,
    AuthFailed,
    CannotConnect,
    NoPassword,
    NotRecipeSage,
    RateLimited,
    RecipeSageClient,
    discover_api_base,
    normalize_url,
    served_base,
    websocket_url,
)

from .conftest import API, EMAIL, PASSWORD, SPEC, TOKEN, URL, USER_ID, mock_server

LOGIN = f"{API}/compat/v2/users/login"
VALIDATE = f"{API}/compat/v2/users/validateSession"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("recipes.example.com", "https://recipes.example.com"),
        ("  https://Recipes.Example.com/  ", "https://recipes.example.com"),
        ("http://192.0.2.10:8080/", "http://192.0.2.10:8080"),
        ("https://example.com/recipesage/", "https://example.com/recipesage"),
    ],
)
def test_normalize_url(raw: str, expected: str) -> None:
    assert normalize_url(raw) == expected


@pytest.mark.parametrize("raw", ["ftp://example.com", "https://user:pw@example.com", "https://"])
def test_normalize_url_rejects(raw: str) -> None:
    with pytest.raises(NotRecipeSage):
        normalize_url(raw)


@pytest.mark.parametrize(
    ("api", "expected"),
    [
        ("https://recipes.example.com/api", "wss://recipes.example.com/grip/ws"),
        ("http://192.0.2.10:8080/api", "ws://192.0.2.10:8080/grip/ws"),
        ("https://api.recipesage.com", "wss://grip.recipesage.com/ws"),
    ],
)
def test_websocket_url(api: str, expected: str) -> None:
    assert websocket_url(api) == expected


async def test_discover_self_hosted(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_server(aioclient_mock)
    base, paths = await discover_api_base(async_get_clientsession(hass), URL)
    assert base == API
    assert "/compat/v2/users/login" in paths


async def test_discover_api_at_root(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """The hosted service serves the API at the root of its own host."""
    aioclient_mock.get("https://api.example.com/api/openapi.json", status=404)
    aioclient_mock.get("https://api.example.com/openapi.json", json=SPEC)
    base, _ = await discover_api_base(async_get_clientsession(hass), "https://api.example.com")
    assert base == "https://api.example.com"


async def test_discover_url_already_ends_in_api(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_server(aioclient_mock)
    base, _ = await discover_api_base(async_get_clientsession(hass), API)
    assert base == API


@pytest.mark.parametrize(
    ("requested", "served_from", "expected"),
    [
        (API, f"{API}/openapi.json", API),
        # The hosted web address redirects its API to api.recipesage.com.
        ("https://recipesage.com/api", "https://api.recipesage.com/api/openapi.json", "https://api.recipesage.com/api"),
        # A reverse proxy moving plain http to https.
        ("http://recipes.example.com/api", f"{API}/openapi.json", API),
    ],
)
def test_served_base_follows_redirects(requested: str, served_from: str, expected: str) -> None:
    assert served_base(requested, served_from) == expected


@pytest.mark.parametrize(
    "served_from", ["http://recipes.example.com/api/openapi.json", "https://user:pw@recipes.example.com/openapi.json"]
)
def test_served_base_refuses_unsafe_redirects(served_from: str) -> None:
    with pytest.raises(NotRecipeSage):
        served_base(API, served_from)


async def test_discover_not_recipesage(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/openapi.json", text="<html>hello</html>")
    aioclient_mock.get(f"{URL}/openapi.json", json={"paths": {"/something/else": {}}})
    with pytest.raises(NotRecipeSage):
        await discover_api_base(async_get_clientsession(hass), URL)


async def test_discover_unreachable(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"{API}/openapi.json", exc=aiohttp.ClientConnectionError())
    aioclient_mock.get(f"{URL}/openapi.json", exc=TimeoutError())
    with pytest.raises(CannotConnect):
        await discover_api_base(async_get_clientsession(hass), URL)


async def test_login(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_server(aioclient_mock)
    client = RecipeSageClient(async_get_clientsession(hass), API)
    result = await client.login(EMAIL, PASSWORD)
    assert (result.token, result.user_id, result.email) == (TOKEN, USER_ID, EMAIL)
    assert aioclient_mock.mock_calls[-1][2] == {"email": EMAIL, "password": PASSWORD}
    # The token is now used for authenticated calls.
    await client.validate_session()
    assert aioclient_mock.mock_calls[-1][3]["Authorization"] == f"Bearer {TOKEN}"


@pytest.mark.parametrize(
    ("status", "error"),
    [(403, AuthFailed), (404, AuthFailed), (409, NoPassword), (500, CannotConnect), (400, ApiError)],
)
async def test_login_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, status: int, error: type) -> None:
    aioclient_mock.post(LOGIN, status=status, json={"message": "nope"})
    with pytest.raises(error):
        await RecipeSageClient(async_get_clientsession(hass), API).login(EMAIL, PASSWORD)


async def test_rate_limited(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.post(LOGIN, status=429, headers={"Retry-After": "30"})
    with pytest.raises(RateLimited) as info:
        await RecipeSageClient(async_get_clientsession(hass), API).login(EMAIL, PASSWORD)
    assert info.value.retry_after == 30


async def test_expired_session(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(VALIDATE, status=401)
    with pytest.raises(AuthFailed):
        await RecipeSageClient(async_get_clientsession(hass), API, TOKEN).validate_session()


async def test_no_token_means_not_logged_in(hass: HomeAssistant) -> None:
    with pytest.raises(AuthFailed):
        await RecipeSageClient(async_get_clientsession(hass), API).validate_session()


async def test_invalid_json(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(VALIDATE, text="not json")
    with pytest.raises(ApiError):
        await RecipeSageClient(async_get_clientsession(hass), API, TOKEN).validate_session()


async def test_secrets_never_in_reprs_or_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    mock_server(aioclient_mock)
    client = RecipeSageClient(async_get_clientsession(hass), API, TOKEN)
    assert TOKEN not in repr(client)
    result = await RecipeSageClient(async_get_clientsession(hass), API).login(EMAIL, PASSWORD)
    assert TOKEN not in repr(result)
    assert EMAIL not in repr(result)

    aioclient_mock.clear_requests()
    aioclient_mock.get(VALIDATE, exc=aiohttp.ClientConnectionError(f"failed {API}?token={TOKEN}"))
    with pytest.raises(CannotConnect) as info:
        await client.validate_session()
    assert TOKEN not in str(info.value)
    assert info.value.__cause__ is None
    assert info.value.__suppress_context__
