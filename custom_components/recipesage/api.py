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

from .models import (
    Friend,
    MealPlan,
    MealPlanItem,
    Recipe,
    RecipeSummary,
    ShoppingList,
    ShoppingListItem,
)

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
SHOPPING = f"{COMPAT_PREFIX}/shoppingLists"
MEAL_PLANS = f"{COMPAT_PREFIX}/mealPlans"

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


def served_base(requested: str, served_from: str) -> str:
    """The API base the spec was actually served from, after any redirects.

    A redirect (http to https, or recipesage.com to api.recipesage.com) must
    become the stored address: later POSTs, such as sign-in, would otherwise
    hit the redirect and be turned into GETs, and the realtime address is
    derived from it. A redirect from https down to http is refused, so the
    password is never sent unencrypted when the user asked for https.
    """
    parts = urlsplit(served_from)
    if urlsplit(requested).scheme == "https" and parts.scheme != "https":
        raise NotRecipeSage("redirected from https to http")
    if parts.username or parts.password or not parts.hostname:
        raise NotRecipeSage("redirected to an unusable address")
    path = parts.path.removesuffix("/openapi.json").rstrip("/")
    return urlunsplit((parts.scheme, parts.netloc.lower(), path, "", ""))


async def discover_api_base(session: aiohttp.ClientSession, url: str) -> tuple[str, frozenset[str]]:
    """Find the API base for a RecipeSage URL and return it with the spec's paths.

    Self-hosted instances serve the API under `<host>/api`; the hosted service
    serves it at `api.recipesage.com` (and redirects recipesage.com/api there).
    Try both, and keep the address the spec really came from.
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
                served_from = str(response.url)
        except (aiohttp.ClientError, TimeoutError, ValueError):
            continue
        paths = spec.get("paths") if isinstance(spec, dict) else None
        if isinstance(paths, dict) and LOGIN_PATH in paths:
            return served_base(base, served_from), frozenset(p for p in paths if p.startswith(COMPAT_PREFIX))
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

    # Shopping lists and meal plans. Lists and plans themselves are never
    # created or deleted (docs/REQUIREMENTS.md); only their items change.
    # Writes are only ever made through gateway.WriteGateway, which checks
    # permissions and conflicts and journals every change (decision 0003).

    async def _list(
        self, path: str, params: dict[str, Any] | None, parser: Callable[[dict[str, Any]], Any]
    ) -> list[Any]:
        data = await self._request("GET", path, params=params)
        if not isinstance(data, list):
            raise ApiError(f"unexpected {path.rsplit('/', 1)[-1]} response")
        return _parse(parser, data, path.rsplit("/", 1)[-1])

    async def get_shopping_lists(self) -> list[ShoppingList]:
        return await self._list(f"{SHOPPING}/getShoppingLists", None, ShoppingList.from_api)

    async def get_shopping_list_items(self, list_id: str) -> list[ShoppingListItem]:
        return await self._list(
            f"{SHOPPING}/getShoppingListItems", {"shoppingListId": list_id}, ShoppingListItem.from_api
        )

    async def create_shopping_list_items(self, list_id: str, items: list[dict[str, Any]], reference: str) -> None:
        """`items`: title, recipe_id, and optionally completed and category."""
        payload = [
            {
                "title": item["title"],
                "recipeId": item.get("recipe_id"),
                **({"completed": item["completed"]} if "completed" in item else {}),
                **({"categoryTitle": item["category"]} if item.get("category") else {}),
            }
            for item in items
        ]
        await self._request(
            "POST",
            f"{SHOPPING}/createShoppingListItems",
            json={"shoppingListId": list_id, "items": payload, "reference": reference},
        )

    async def update_shopping_list_items(
        self, list_id: str, changes: dict[str, dict[str, Any]], reference: str
    ) -> None:
        """Partial update: only the fields given per item ID change."""
        names = {"title": "title", "completed": "completed", "category": "categoryTitle", "recipe_id": "recipeId"}
        payload = [{"id": item_id, **{names[k]: v for k, v in fields.items()}} for item_id, fields in changes.items()]
        await self._request(
            "POST",
            f"{SHOPPING}/updateShoppingListItems",
            json={"shoppingListId": list_id, "items": payload, "reference": reference},
        )

    async def delete_shopping_list_items(self, list_id: str, item_ids: list[str], reference: str) -> None:
        await self._request(
            "POST",
            f"{SHOPPING}/deleteShoppingListItems",
            json={"shoppingListId": list_id, "ids": item_ids, "reference": reference},
        )

    async def get_meal_plans(self) -> list[MealPlan]:
        return await self._list(f"{MEAL_PLANS}/getMealPlans", None, MealPlan.from_api)

    async def get_meal_plan_items(self, plan_id: str, start: str, end: str) -> list[MealPlanItem]:
        """Items scheduled between `start` and `end` (YYYY-MM-DD, inclusive)."""
        return await self._list(
            f"{MEAL_PLANS}/getMealPlanItemsByDateRange",
            {"mealPlanId": plan_id, "startDate": start, "endDate": end},
            MealPlanItem.from_api,
        )

    @staticmethod
    def _meal_payload(fields: dict[str, Any]) -> dict[str, Any]:
        return {
            "title": fields["title"],
            "scheduledDate": fields["date"],
            "meal": fields["meal"],
            "recipeId": fields.get("recipe_id"),
            "notes": fields.get("notes") or "",
        }

    async def create_meal_plan_items(self, plan_id: str, items: list[dict[str, Any]], reference: str) -> None:
        await self._request(
            "POST",
            f"{MEAL_PLANS}/createMealPlanItems",
            json={"mealPlanId": plan_id, "items": [self._meal_payload(i) for i in items], "reference": reference},
        )

    async def update_meal_plan_items(self, plan_id: str, items: dict[str, dict[str, Any]], reference: str) -> None:
        """Full replace (the API requires every field), so callers pass complete items."""
        await self._request(
            "POST",
            f"{MEAL_PLANS}/updateMealPlanItems",
            json={
                "mealPlanId": plan_id,
                "items": [{"id": item_id, **self._meal_payload(f)} for item_id, f in items.items()],
                "reference": reference,
            },
        )

    async def delete_meal_plan_items(self, plan_id: str, item_ids: list[str], reference: str) -> None:
        await self._request(
            "POST",
            f"{MEAL_PLANS}/deleteMealPlanItems",
            json={"mealPlanId": plan_id, "ids": item_ids, "reference": reference},
        )
