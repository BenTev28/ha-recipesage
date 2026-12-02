"""Base entity: one device per RecipeSage account."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RecipeBookCoordinator


def device_info(entry: ConfigEntry) -> DeviceInfo:
    """One device per RecipeSage account."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        entry_type=DeviceEntryType.SERVICE,
        manufacturer="RecipeSage (unofficial integration)",
    )


class RecipeSageEntity(CoordinatorEntity[RecipeBookCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: RecipeBookCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = device_info(coordinator.config_entry)
