"""Per-account data coordinator.

Phase 1 only keeps the session alive and records which API features the
server offers. Recipes, shopping lists and meal plans are added in later phases.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthFailed, RateLimited, RecipeSageClient, RecipeSageError
from .const import DOMAIN, SESSION_CHECK_INTERVAL

_LOGGER = logging.getLogger(__name__)

type RecipeSageConfigEntry = ConfigEntry[RecipeSageCoordinator]


@dataclass(frozen=True, slots=True)
class RecipeSageData:
    """What the coordinator knows about the account and server."""

    api_paths: frozenset[str]


class RecipeSageCoordinator(DataUpdateCoordinator[RecipeSageData]):
    """Keeps one account's session alive and holds its data."""

    config_entry: RecipeSageConfigEntry

    def __init__(self, hass: HomeAssistant, entry: RecipeSageConfigEntry, client: RecipeSageClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SESSION_CHECK_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> RecipeSageData:
        try:
            await self.client.validate_session()
            api_paths = self.data.api_paths if self.data else await self.client.get_api_paths()
        except AuthFailed as err:
            raise ConfigEntryAuthFailed("The RecipeSage session has ended; sign in again") from err
        except RateLimited as err:
            raise UpdateFailed("RecipeSage is rate limiting requests", retry_after=err.retry_after) from err
        except RecipeSageError as err:
            raise UpdateFailed(f"Could not reach RecipeSage: {err}") from err
        return RecipeSageData(api_paths=api_paths)

    def supports(self, path: str) -> bool:
        """Whether the server's API has this `/compat/v2` route (docs/decisions/0002)."""
        return self.data is not None and path in self.data.api_paths
