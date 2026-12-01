"""Shared fixtures. All data here is made up; never use a real instance or account."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.const import CONF_USER_ID, DOMAIN

pytest_plugins = ["pytest_homeassistant_custom_component"]

HOST = "recipes.example.com"
URL = f"https://{HOST}"
API = f"{URL}/api"
USER_ID = "00000000-0000-4000-8000-000000000001"
OTHER_USER_ID = "00000000-0000-4000-8000-000000000002"
EMAIL = "cook@example.com"
PASSWORD = "correct horse battery staple"
TOKEN = "a1" * 48  # 96 hex characters, like a real session token
NEW_TOKEN = "b2" * 48
NAME = "Test Cook"

SPEC_PATHS = [
    "/compat/v2/users/login",
    "/compat/v2/users/logout",
    "/compat/v2/users/validateSession",
    "/compat/v2/users/getMe",
    "/compat/v2/shoppingLists/getShoppingLists",
]
SPEC = {"openapi": "3.1.0", "info": {"title": "RecipeSage API"}, "paths": {p: {} for p in SPEC_PATHS}}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let HA load custom_components/recipesage in every test."""
    return


def mock_server(
    aioclient_mock: AiohttpClientMocker, api: str = API, user_id: str = USER_ID, token: str = TOKEN
) -> None:
    """A healthy RecipeSage API at `api`."""
    aioclient_mock.get(f"{api}/openapi.json", json=SPEC)
    aioclient_mock.post(f"{api}/compat/v2/users/login", json={"token": token, "userId": user_id, "email": EMAIL})
    aioclient_mock.get(f"{api}/compat/v2/users/getMe", json={"id": user_id, "name": NAME, "handle": None})
    aioclient_mock.get(f"{api}/compat/v2/users/validateSession", json="Valid")
    aioclient_mock.post(f"{api}/compat/v2/users/logout", json="Ok")


@pytest.fixture
def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=NAME,
        unique_id=f"{HOST}:{USER_ID}",
        data={"url": API, "verify_ssl": True, "email": EMAIL, CONF_USER_ID: USER_ID, "token": TOKEN},
    )


@pytest.fixture
def mock_setup_entry() -> Generator[None]:
    with patch("custom_components.recipesage.async_setup_entry", return_value=True):
        yield
