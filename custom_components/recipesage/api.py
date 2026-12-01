"""HTTP client for RecipeSage's public REST API (`/compat/v2`).

See docs/decisions/0001 and 0002. The session token must never appear in
logs, exceptions or reprs: errors raised here carry only a status code and
the route name, never a URL with credentials or request headers.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from http import HTTPStatus
import json as jsonlib
import logging
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import aiohttp

from .models import Friend, Recipe, RecipeSummary

_LOGGER = logging.getLogger(__name__)

COMPAT_PREFIX = "/compat/v2"
LOGIN_PATH = f"{COMPAT_PREFIX}/users/login"
LOGOUT_PATH = f"{COMPAT_PREFIX}/users/logout"
VALIDATE_SESSION_PATH = f"{COMPAT_PREFIX}/users/validateSession"
GET_ME_PATH = f"{COMPAT_PREFIX}/users/getMe"
GET_RECIPES_PATH = f"{COMPAT_PREFIX}/recipes/getRecipes"
GET_RECIPE_PATH = f"{COMPAT_PREFIX}/recipes/getRecipe"
SEARCH_RECIPES_PATH = f"{COMPAT_PREFIX}/recipes/searchRecipes"
GET_LABELS_PATH = f"{COMPAT_PREFIX}/labels/getLabels"
GET_FRIENDS_PATH = f"{COMPAT_PREFIX}/users/getMyFriends"

RECIPE_PAGE_SIZE = 200  # the API's maximum
MAX_RECIPES = 10_000  # stop paging past this; protects HA's memory on very large collections

HOSTED_API_HOST = "api.recipesage.com"
HOSTED_WEBSOCKET_URL = "wss://grip.recipesage.com/ws"

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


class RecipeSageError(Exception):
    """Base error. Messages never contain tokens, passwords or URLs."""


class CannotConnect(RecipeSageError):
    """The server could not be reached or answered with a server error."""


class NotRecipeSage(RecipeSageError):
    """The URL answered, but not with a RecipeSage API."""


class AuthFailed(RecipeSageError):
    """Wrong email or password, or the session token is no longer valid."""


class NoPassword(RecipeSageError):
    """The account signs in with Google or Apple and has no password."""


class RateLimited(RecipeSageError):
    """The server asked us to slow down (HTTP 429)."""

    def __init__(self, retry_after: float | None) -> None:
        super().__init__(f"rate limited, retry after {retry_after}s" if retry_after else "rate limited")
        self.retry_after = retry_after


class ApiError(RecipeSageError):
    """Any other unexpected response."""


@dataclass(frozen=True, slots=True)
class LoginResult:
    """What a successful login returns."""

    token: str = field(repr=False)
    user_id: str
    email: str = field(repr=False)


def normalize_url(url: str) -> str:
    """Turn what the user typed into `scheme://host[:port][/path]` with no trailing slash."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise NotRecipeSage("not an http(s) URL")
    if parts.username or parts.password:
        # Credentials in the URL would end up stored and logged; refuse them.
        raise NotRecipeSage("URL must not contain credentials")
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path.rstrip("/"), "", ""))


def websocket_url(api_base: str) -> str:
    """Derive the realtime websocket URL (without token) from the API base."""
    parts = urlsplit(api_base)
    if parts.hostname == HOSTED_API_HOST:
        return HOSTED_WEBSOCKET_URL
    scheme = "wss" if parts.scheme == "https" else "ws"
    path = parts.path.removesuffix("/api")
    return urlunsplit((scheme, parts.netloc, f"{path}/grip/ws", "", ""))


def _retry_after(response: aiohttp.ClientResponse) -> float | None:
    value = response.headers.get("Retry-After")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


async def discover_api_base(session: aiohttp.ClientSession, url: str) -> tuple[str, frozenset[str]]:
    """Find the API base for a RecipeSage URL and return it with the spec's paths.

    Self-hosted instances serve the API under `<host>/api`; the hosted service
    serves it at the root of `api.recipesage.com`. Try both.
    """
    url = normalize_url(url)
    candidates = [url] if url.endswith("/api") else [f"{url}/api", url]
    reached = False
    for base in candidates:
        try:
            async with session.get(f"{base}/openapi.json", timeout=REQUEST_TIMEOUT) as response:
                reached = True
                if response.status != HTTPStatus.OK:
                    continue
                spec = jsonlib.loads(await response.text())
        except (aiohttp.ClientError, TimeoutError, ValueError):
            continue
        paths = spec.get("paths") if isinstance(spec, dict) else None
        if isinstance(paths, dict) and LOGIN_PATH in paths:
            return base, frozenset(p for p in paths if p.startswith(COMPAT_PREFIX))
    if reached:
        raise NotRecipeSage("no RecipeSage API found at this URL")
    raise CannotConnect("could not reach the server")


def _parse[T](parser: Callable[[dict[str, Any]], T], items: list[Any], route: str) -> list[T]:
    try:
        return [parser(raw) for raw in items]
    except (KeyError, TypeError, AttributeError):
        raise ApiError(f"unexpected {route} response") from None


class RecipeSageClient:
    """A thin, typed wrapper around the RecipeSage REST routes this integration uses."""

    def __init__(self, session: aiohttp.ClientSession, api_base: str, token: str | None = None) -> None:
        self._session = session
        self._base = api_base
        self._token = token

    def __repr__(self) -> str:
        return f"RecipeSageClient(api_base={self._base!r}, authenticated={self._token is not None})"

    @property
    def api_base(self) -> str:
        return self._base

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> Any:
        headers = {"Accept": "application/json"}
        if auth:
            if self._token is None:
                raise AuthFailed("not logged in")
            headers["Authorization"] = f"Bearer {self._token}"
        _LOGGER.debug("%s %s", method, path)
        try:
            async with self._session.request(
                method,
                f"{self._base}{path}",
                json=json,
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            ) as response:
                status = response.status
                if status == HTTPStatus.TOO_MANY_REQUESTS:
                    raise RateLimited(_retry_after(response))
                if (
                    status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN, HTTPStatus.NOT_FOUND)
                    and path == LOGIN_PATH
                ):
                    # Unknown email (404) and wrong password (403) look the same to the user.
                    raise AuthFailed("invalid credentials")
                if status == HTTPStatus.UNAUTHORIZED:
                    raise AuthFailed("session is no longer valid")
                if status == HTTPStatus.CONFLICT and path == LOGIN_PATH:
                    raise NoPassword("account has no password")
                if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
                    raise CannotConnect(f"{path} returned {status}")
                if status >= HTTPStatus.BAD_REQUEST:
                    raise ApiError(f"{path} returned {status}")
                text = await response.text()
                return jsonlib.loads(text) if text else None
        except (aiohttp.ClientError, TimeoutError) as err:
            # Don't chain: aiohttp errors can carry request info, including headers.
            raise CannotConnect(f"{path}: {type(err).__name__}") from None
        except ValueError:
            raise ApiError(f"{path} returned invalid JSON") from None

    async def get_api_paths(self) -> frozenset[str]:
        """Return the `/compat/v2` paths the server's OpenAPI spec lists (for feature detection)."""
        spec = await self._request("GET", "/openapi.json", auth=False)
        paths = spec.get("paths") if isinstance(spec, dict) else None
        if not isinstance(paths, dict):
            raise ApiError("unexpected OpenAPI spec")
        return frozenset(p for p in paths if p.startswith(COMPAT_PREFIX))

    async def login(self, email: str, password: str) -> LoginResult:
        """Log in and keep the session token. The password is not kept."""
        data = await self._request("POST", LOGIN_PATH, json={"email": email, "password": password}, auth=False)
        try:
            result = LoginResult(token=data["token"], user_id=data["userId"], email=data["email"])
        except (KeyError, TypeError):
            raise ApiError("unexpected login response") from None
        self._token = result.token
        return result

    async def validate_session(self) -> None:
        """Raise AuthFailed if the token is no longer valid. Using it also extends it."""
        await self._request("GET", VALIDATE_SESSION_PATH)

    async def get_display_name(self) -> str | None:
        """The account's profile name (or handle), used to title the config entry."""
        data = await self._request("GET", GET_ME_PATH)
        if not isinstance(data, dict):
            return None
        return data.get("name") or data.get("handle") or None

    async def logout(self) -> None:
        """End the session on the server."""
        await self._request("POST", LOGOUT_PATH)
        self._token = None

    # Recipe book (read-only). There are deliberately no methods that create,
    # edit or delete recipes (docs/REQUIREMENTS.md).

    async def get_recipes(
        self, user_ids: list[str] | None = None, labels: list[str] | None = None
    ) -> list[RecipeSummary]:
        """All recipes in the main folder, sorted by title. `user_ids` selects a friend's recipes."""
        body: dict[str, Any] = {
            "folder": "main",
            "orderBy": "title",
            "orderDirection": "asc",
            "limit": RECIPE_PAGE_SIZE,
        }
        if user_ids:
            body["userIds"] = user_ids
        if labels:
            body["labels"] = labels
        recipes: list[RecipeSummary] = []
        offset = 0
        while offset < MAX_RECIPES:
            data = await self._request("POST", GET_RECIPES_PATH, json={**body, "offset": offset})
            page = data.get("recipes") if isinstance(data, dict) else None
            if not isinstance(page, list):
                raise ApiError("unexpected getRecipes response")
            recipes.extend(_parse(RecipeSummary.from_api, page, "getRecipes"))
            offset += len(page)
            if not page or offset >= int(data.get("totalCount", 0)):
                break
        return recipes

    async def get_recipe(self, recipe_id: str) -> Recipe:
        data = await self._request("GET", GET_RECIPE_PATH, params={"id": recipe_id})
        if not isinstance(data, dict) or "id" not in data:
            raise ApiError("unexpected getRecipe response")
        return _parse(Recipe.from_api, [data], "getRecipe")[0]

    async def search_recipes(
        self, term: str, user_ids: list[str] | None = None, labels: list[str] | None = None
    ) -> list[RecipeSummary]:
        """RecipeSage's own full-text search (titles, ingredients, instructions and more)."""
        body: dict[str, Any] = {"searchTerm": term, "folder": "main"}
        if user_ids:
            body["userIds"] = user_ids
        if labels:
            body["labels"] = labels
        data = await self._request("POST", SEARCH_RECIPES_PATH, json=body)
        page = data.get("recipes") if isinstance(data, dict) else None
        if not isinstance(page, list):
            raise ApiError("unexpected searchRecipes response")
        return _parse(RecipeSummary.from_api, page, "searchRecipes")

    async def get_labels(self) -> list[str]:
        """Titles of the account's own labels, sorted."""
        data = await self._request("GET", GET_LABELS_PATH)
        if not isinstance(data, list):
            raise ApiError("unexpected getLabels response")
        return sorted(
            {item["title"] for item in data if isinstance(item, dict) and item.get("title")}, key=str.casefold
        )

    async def get_friends(self) -> list[Friend]:
        """Accepted friends (not pending requests), sorted by name."""
        data = await self._request("GET", GET_FRIENDS_PATH)
        friends = data.get("friends") if isinstance(data, dict) else None
        if not isinstance(friends, list):
            raise ApiError("unexpected getMyFriends response")
        return sorted(_parse(Friend.from_api, friends, "getMyFriends"), key=lambda f: f.name.casefold())
