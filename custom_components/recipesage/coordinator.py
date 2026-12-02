"""Per-account data coordinators.

- `RecipeSageCoordinator` keeps the session alive and records which API
  features the server offers.
- `RecipeBookCoordinator` holds the account's recipes, labels and friends
  (read-only; phase 2).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
import logging
import re
import time
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError, ServiceValidationError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiError, AuthFailed, RateLimited, RecipeSageClient, RecipeSageError
from .const import (
    CONF_FRIEND_LISTS,
    DOMAIN,
    FRIEND_RECIPES_TTL,
    RECIPE_REFRESH_INTERVAL,
    SESSION_CHECK_INTERVAL,
)
from .models import Friend, RecipeSummary

if TYPE_CHECKING:
    from .audit import AuditJournal
    from .gateway import EchoTracker, WriteGateway
    from .meal_plans import MealPlanCoordinator
    from .realtime import RealtimeListener
    from .shopping import ShoppingListCoordinator

_LOGGER = logging.getLogger(__name__)

UUID_PATTERN = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


@dataclass(slots=True)
class RecipeSageRuntime:
    """Everything one config entry holds while loaded."""

    client: RecipeSageClient
    session: RecipeSageCoordinator
    recipes: RecipeBookCoordinator
    journal: AuditJournal
    echoes: EchoTracker
    gateway: WriteGateway
    realtime: RealtimeListener
    shopping: ShoppingListCoordinator | None
    meal_plans: MealPlanCoordinator | None = None


type RecipeSageConfigEntry = ConfigEntry[RecipeSageRuntime]


async def _call[T](fetch: Callable[[], Awaitable[T]]) -> T:
    """Run an API call, turning client errors into what coordinators expect."""
    try:
        return await fetch()
    except AuthFailed as err:
        raise ConfigEntryAuthFailed("The RecipeSage session has ended; sign in again") from err
    except RateLimited as err:
        raise UpdateFailed("RecipeSage is rate limiting requests", retry_after=err.retry_after) from err
    except RecipeSageError as err:
        raise UpdateFailed(f"Could not reach RecipeSage: {err}") from err


@dataclass(frozen=True, slots=True)
class SessionData:
    """What the session coordinator knows about the server."""

    api_paths: frozenset[str]


class RecipeSageCoordinator(DataUpdateCoordinator[SessionData]):
    """Keeps one account's session alive."""

    config_entry: RecipeSageConfigEntry

    def __init__(self, hass: HomeAssistant, entry: RecipeSageConfigEntry, client: RecipeSageClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} session", update_interval=SESSION_CHECK_INTERVAL
        )
        self.client = client

    async def _async_update_data(self) -> SessionData:
        await _call(self.client.validate_session)
        api_paths = self.data.api_paths if self.data else await _call(self.client.get_api_paths)
        return SessionData(api_paths=api_paths)

    def supports(self, path: str) -> bool:
        """Whether the server's API has this `/compat/v2` route (docs/decisions/0002)."""
        return self.data is not None and path in self.data.api_paths


@dataclass(frozen=True, slots=True)
class RecipeBook:
    """The account's recipe book."""

    recipes: list[RecipeSummary]
    labels: list[str]
    friends: list[Friend]
    friend_recipes: dict[str, list[RecipeSummary]] = field(default_factory=dict)

    def recipes_with_label(self, label: str) -> list[RecipeSummary]:
        return [recipe for recipe in self.recipes if label in recipe.labels]

    def friend(self, friend_id: str) -> Friend | None:
        return next((friend for friend in self.friends if friend.id == friend_id), None)


class RecipeBookCoordinator(DataUpdateCoordinator[RecipeBook]):
    """Recipes, labels and friends for one account. Read-only."""

    config_entry: RecipeSageConfigEntry

    def __init__(self, hass: HomeAssistant, entry: RecipeSageConfigEntry, client: RecipeSageClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} recipes", update_interval=RECIPE_REFRESH_INTERVAL
        )
        self.client = client
        # Friend recipes fetched on demand for the card: friend id -> (fetched at, recipes).
        self._friend_cache: dict[str, tuple[float, list[RecipeSummary]]] = {}

    async def _async_update_data(self) -> RecipeBook:
        recipes = await _call(self.client.get_recipes)
        labels = await _call(self.client.get_labels)
        friends = await _call(self.client.get_friends)
        friend_ids = {friend.id for friend in friends}
        # Friends chosen in options get their own pick list, so keep their recipes current.
        friend_recipes: dict[str, list[RecipeSummary]] = {}
        for friend_id in self.config_entry.options.get(CONF_FRIEND_LISTS, []):
            if friend_id in friend_ids:
                friend_recipes[friend_id] = await _call(lambda f=friend_id: self.client.get_recipes(user_ids=[f]))
                self._friend_cache[friend_id] = (time.monotonic(), friend_recipes[friend_id])
        return RecipeBook(recipes=recipes, labels=labels, friends=friends, friend_recipes=friend_recipes)

    async def async_get_friend_recipes(self, friend_id: str) -> list[RecipeSummary]:
        """A friend's recipes, as far as their sharing settings allow. Cached briefly."""
        cached = self._friend_cache.get(friend_id)
        if cached and time.monotonic() - cached[0] < FRIEND_RECIPES_TTL.total_seconds():
            return cached[1]
        recipes = await self.client.get_recipes(user_ids=[friend_id])
        self._friend_cache[friend_id] = (time.monotonic(), recipes)
        return recipes

    async def async_resolve_recipe(self, ref: str) -> tuple[str, str]:
        """A recipe's (ID, title), from its ID or its title (any letter case) in the account's own recipes."""
        book = self.data
        known = [*book.recipes, *(r for recipes in book.friend_recipes.values() for r in recipes)]
        if match := next((r for r in known if r.id == ref), None):
            return match.id, match.title
        wanted = ref.strip().casefold()
        matches = [r for r in book.recipes if r.title.casefold() == wanted]
        if len(matches) == 1:
            return matches[0].id, matches[0].title
        if len(matches) > 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="ambiguous_recipe", translation_placeholders={"recipe": ref}
            )
        if UUID_PATTERN.fullmatch(ref.strip()):
            # Perhaps a recipe someone shared: ask RecipeSage for its title (read-only).
            try:
                recipe = await self.client.get_recipe(ref.strip())
            except RecipeSageError as err:
                if isinstance(err, ApiError):
                    raise ServiceValidationError(
                        translation_domain=DOMAIN,
                        translation_key="unknown_recipe",
                        translation_placeholders={"recipe": ref},
                    ) from err
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="request_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            return recipe.id, recipe.title
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unknown_recipe", translation_placeholders={"recipe": ref}
        )
