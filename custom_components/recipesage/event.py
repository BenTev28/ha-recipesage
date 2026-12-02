"""Change events as event entities (phase 6, docs/decisions/0007).

One event entity per shopping list and meal plan ("Groceries changes"). It
fires whenever the list or plan changes: `changed_in_home_assistant` for
changes made through Home Assistant, `changed_elsewhere` for changes made in
RecipeSage's own apps. Automations can pick these in the UI, and they show
in history. The full change is still in the `recipesage_*_changed` bus
events; the entity carries a short summary.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_MEAL_PLAN_CHANGED, EVENT_SHOPPING_LIST_CHANGED, KIND_MEAL_PLAN
from .coordinator import RecipeSageConfigEntry
from .entity import device_info
from .lists import ItemListCoordinator

PARALLEL_UPDATES = 0

CHANGED_IN_HA = "changed_in_home_assistant"
CHANGED_ELSEWHERE = "changed_elsewhere"
MAX_TITLES = 20  # recorded with every event, so keep it short


async def async_setup_entry(
    hass: HomeAssistant, entry: RecipeSageConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    for coordinator in (entry.runtime_data.shopping, entry.runtime_data.meal_plans):
        if coordinator is None:
            continue
        known: set[str] = set()

        @callback
        def add_new(coordinator: ItemListCoordinator = coordinator, known: set[str] = known) -> None:
            new = [cid for cid in coordinator.data.containers if cid not in known]
            known.update(new)
            async_add_entities(ChangesEvent(coordinator, cid) for cid in new)

        add_new()
        entry.async_on_unload(coordinator.async_add_listener(add_new))


def _titles(items: list[dict[str, Any]]) -> list[str]:
    return [str(item.get("title", "")) for item in items][:MAX_TITLES]


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    """What the event entity records: the action and the titles of what changed."""
    return {
        "action": data.get("action"),
        "journal_id": data.get("journal_id"),
        "added": _titles(data.get("added", [])),
        "removed": _titles(data.get("removed", [])),
        "changed": _titles([c["after"] for c in data.get("changed", [])]),
    }


class ChangesEvent(EventEntity):
    """Fires when one shopping list or meal plan changes."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_event_types = [CHANGED_IN_HA, CHANGED_ELSEWHERE]

    def __init__(self, coordinator: ItemListCoordinator, container_id: str) -> None:
        entry = coordinator.config_entry
        self._coordinator = coordinator
        self._container_id = container_id
        self._kind = coordinator.kind
        self._event = EVENT_MEAL_PLAN_CHANGED if coordinator.kind == KIND_MEAL_PLAN else EVENT_SHOPPING_LIST_CHANGED
        self._attr_unique_id = f"{entry.entry_id}_{coordinator.kind}_{container_id}_changes"
        self._attr_device_info = device_info(entry)
        self._attr_translation_key = f"{coordinator.kind}_changes"
        self._attr_translation_placeholders = {"name": coordinator.data.containers[container_id].title}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        entry_id = self._coordinator.config_entry.entry_id

        @callback
        def matches(event_data: dict[str, Any]) -> bool:
            return (
                event_data.get("config_entry_id") == entry_id and event_data.get("container_id") == self._container_id
            )

        self.async_on_remove(self.hass.bus.async_listen(self._event, self._handle, event_filter=matches))

    @callback
    def _handle(self, event: Event) -> None:
        origin = CHANGED_ELSEWHERE if event.data.get("origin") == "external" else CHANGED_IN_HA
        self._trigger_event(origin, summarize(event.data))
        self.async_write_ha_state()
