"""Shopping lists: a coordinator mirroring every list the account can see (phase 4).

Updates arrive from the realtime listener within seconds; polling covers
the gaps (often while the websocket is down, rarely while it's up). Any
difference found by a refresh that isn't the integration's own write fires
`recipesage_shopping_list_changed` with `origin: external`.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import RecipeSageClient, RecipeSageError
from .const import (
    DOMAIN,
    EVENT_SHOPPING_LIST_CHANGED,
    KIND_SHOPPING_LIST,
    SHOPPING_POLL_CONNECTED,
    SHOPPING_POLL_DISCONNECTED,
    SIGNAL_REALTIME_STATE,
    SIGNAL_SHOPPING_LIST_UPDATED,
)
from .coordinator import RecipeSageConfigEntry, _call
from .gateway import diff_items
from .models import ShoppingList, ShoppingListItem

_LOGGER = logging.getLogger(__name__)
ORDER_STORAGE_VERSION = 1


def display_category(category: str | None) -> str | None:
    """RecipeSage marks automatically chosen categories with a `::` prefix."""
    if not category:
        return None
    return category.removeprefix("::") or None


@dataclass(slots=True)
class ShoppingData:
    lists: dict[str, ShoppingList] = field(default_factory=dict)
    items: dict[str, list[ShoppingListItem]] = field(default_factory=dict)


def _snapshot(items: list[ShoppingListItem]) -> dict[str, dict[str, Any]]:
    return {item.id: item.fields() for item in items}


class ShoppingListCoordinator(DataUpdateCoordinator[ShoppingData]):
    """Every shopping list of one account, with items."""

    config_entry: RecipeSageConfigEntry

    def __init__(self, hass: HomeAssistant, entry: RecipeSageConfigEntry, client: RecipeSageClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} shopping lists",
            update_interval=SHOPPING_POLL_DISCONNECTED,
        )
        self.client = client
        self.lock = asyncio.Lock()
        # HA-only manual order (the to-do "move" action), per list.
        self._order_store: Store[dict[str, list[str]]] = Store(
            hass, ORDER_STORAGE_VERSION, f"{DOMAIN}.shopping_order.{entry.entry_id}"
        )
        self._order: dict[str, list[str]] = {}

    async def async_setup(self) -> None:
        self._order = await self._order_store.async_load() or {}
        entry_id = self.config_entry.entry_id
        self.config_entry.async_on_unload(
            async_dispatcher_connect(self.hass, SIGNAL_SHOPPING_LIST_UPDATED.format(entry_id), self._on_realtime)
        )
        self.config_entry.async_on_unload(
            async_dispatcher_connect(self.hass, SIGNAL_REALTIME_STATE.format(entry_id), self._on_realtime_state)
        )

    async def async_remove_store(self) -> None:
        await self._order_store.async_remove()

    @callback
    def _on_realtime_state(self, connected: bool) -> None:
        self.update_interval = SHOPPING_POLL_CONNECTED if connected else SHOPPING_POLL_DISCONNECTED

    @callback
    def _on_realtime(self, list_id: str, echo: bool) -> None:
        if self.data is None or list_id not in self.data.lists:
            # A list we don't know yet (newly shared with us, say): reload everything.
            self.hass.async_create_task(self.async_request_refresh())
            return
        self.hass.async_create_task(self.async_refresh_list(list_id, echo))

    async def _async_update_data(self) -> ShoppingData:
        async with self.lock:
            lists = {lst.id: lst for lst in await _call(self.client.get_shopping_lists)}
            items: dict[str, list[ShoppingListItem]] = {}
            for list_id in lists:
                items[list_id] = await _call(lambda i=list_id: self.client.get_shopping_list_items(i))
            if self.data is not None:
                for list_id, new in items.items():
                    if list_id in self.data.items:
                        self._fire_external(list_id, self.data.items[list_id], new)
            return ShoppingData(lists=lists, items=items)

    async def async_refresh_list(self, list_id: str, echo: bool = False) -> None:
        """Refetch one list after a realtime message."""
        async with self.lock:
            try:
                items = await self.client.get_shopping_list_items(list_id)
            except RecipeSageError as err:
                _LOGGER.debug("Could not refresh a shopping list: %s", err)
                return
            if self.data is None:
                return
            if not echo and list_id in self.data.items:
                self._fire_external(list_id, self.data.items[list_id], items)
            self._set_items(list_id, items)

    @callback
    def apply(self, container_id: str, items: list[ShoppingListItem]) -> None:
        """The list right after one of our own writes (called by the gateway, holding `lock`)."""
        if self.data is not None and container_id in self.data.lists:
            self._set_items(container_id, items)

    @callback
    def _set_items(self, list_id: str, items: list[ShoppingListItem]) -> None:
        assert self.data is not None
        self.async_set_updated_data(ShoppingData(lists=self.data.lists, items={**self.data.items, list_id: items}))

    @callback
    def _fire_external(self, list_id: str, old: list[ShoppingListItem], new: list[ShoppingListItem]) -> None:
        diff = diff_items(_snapshot(old), _snapshot(new))
        if not any(diff.values()):
            return
        self.hass.bus.async_fire(
            EVENT_SHOPPING_LIST_CHANGED,
            {
                "config_entry_id": self.config_entry.entry_id,
                "kind": KIND_SHOPPING_LIST,
                "container_id": list_id,
                "origin": "external",
                "action": "sync",
                **diff,
            },
        )

    # Order (HA only)

    def ordered_items(self, list_id: str) -> list[ShoppingListItem]:
        """Items in the HA-only manual order; items never moved follow, by category then title."""
        items = list(self.data.items.get(list_id, [])) if self.data else []
        position = {item_id: n for n, item_id in enumerate(self._order.get(list_id, []))}
        return sorted(
            items,
            key=lambda i: (
                position.get(i.id, len(position)),
                (display_category(i.category) or "￿").casefold(),
                i.title.casefold(),
            ),
        )

    async def async_move(self, list_id: str, uid: str, previous_uid: str | None) -> None:
        order = [item.id for item in self.ordered_items(list_id) if item.id != uid]
        order.insert(order.index(previous_uid) + 1 if previous_uid in order else 0, uid)
        self._order[list_id] = order
        self._order_store.async_delay_save(lambda: self._order, 5)
        self.async_update_listeners()
