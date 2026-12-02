"""Coordinators that mirror RecipeSage's item lists: shopping lists (phase 4) and meal plans (phase 5).

Updates arrive from the realtime listener within seconds; polling covers
the gaps (often while the websocket is down, rarely while it's up). Any
difference a refresh finds that isn't the integration's own write fires the
kind's change event with `origin: external`.

Each coordinator also keeps an HA-only item order (RecipeSage has no order
field), stored per account.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any, ClassVar, Protocol

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import RecipeSageClient, RecipeSageError
from .const import DOMAIN, POLL_CONNECTED, POLL_DISCONNECTED, SIGNAL_REALTIME_STATE
from .coordinator import RecipeSageConfigEntry, _call
from .gateway import diff_items

_LOGGER = logging.getLogger(__name__)
ORDER_STORAGE_VERSION = 1


class Container(Protocol):
    id: str


class Item(Protocol):
    id: str
    title: str
    updated_at: str

    def fields(self) -> dict[str, Any]: ...


@dataclass(slots=True)
class ListData[C, I]:
    """Every list (or plan) of one account, and the items of each."""

    containers: dict[str, C] = field(default_factory=dict)
    items: dict[str, list[I]] = field(default_factory=dict)


class ItemListCoordinator[C: Container, I: Item](DataUpdateCoordinator[ListData[C, I]]):
    """Mirrors one kind of list for one account. Subclasses say how to fetch."""

    config_entry: RecipeSageConfigEntry

    kind: ClassVar[str]
    event: ClassVar[str]
    signal: ClassVar[str]  # realtime dispatcher signal, formatted with the entry ID
    order_key: ClassVar[str]  # storage key part for the HA-only order

    def __init__(self, hass: HomeAssistant, entry: RecipeSageConfigEntry, client: RecipeSageClient) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} {self.kind}", update_interval=POLL_DISCONNECTED
        )
        self.client = client
        self.lock = asyncio.Lock()
        self._order_store: Store[dict[str, list[str]]] = Store(
            hass, ORDER_STORAGE_VERSION, f"{DOMAIN}.{self.order_key}.{entry.entry_id}"
        )
        self._order: dict[str, list[str]] = {}

    # What subclasses provide

    async def _fetch_containers(self) -> list[C]:
        raise NotImplementedError

    async def _fetch_items(self, container_id: str) -> list[I]:
        raise NotImplementedError

    def _comparable(self, items: list[I]) -> list[I]:
        """The items a refresh may compare to spot outside changes."""
        return items

    # Setup

    async def async_setup(self) -> None:
        self._order = await self._order_store.async_load() or {}
        entry_id = self.config_entry.entry_id
        self.config_entry.async_on_unload(
            async_dispatcher_connect(self.hass, self.signal.format(entry_id), self._on_realtime)
        )
        self.config_entry.async_on_unload(
            async_dispatcher_connect(self.hass, SIGNAL_REALTIME_STATE.format(entry_id), self._on_realtime_state)
        )

    async def async_remove_store(self) -> None:
        await self._order_store.async_remove()

    @callback
    def _on_realtime_state(self, connected: bool) -> None:
        self.update_interval = POLL_CONNECTED if connected else POLL_DISCONNECTED

    @callback
    def _on_realtime(self, container_id: str, echo: bool) -> None:
        if self.data is None or container_id not in self.data.containers:
            # One we don't know yet (newly shared with us, say): reload everything.
            self.hass.async_create_task(self.async_request_refresh())
            return
        self.hass.async_create_task(self.async_refresh_container(container_id, echo))

    # Refreshing

    async def _async_update_data(self) -> ListData[C, I]:
        async with self.lock:
            containers = {c.id: c for c in await _call(self._fetch_containers)}
            items: dict[str, list[I]] = {}
            for container_id in containers:
                items[container_id] = await _call(lambda i=container_id: self._fetch_items(i))
            if self.data is not None:
                for container_id, new in items.items():
                    if container_id in self.data.items:
                        self._fire_external(container_id, self.data.items[container_id], new)
            return ListData(containers=containers, items=items)

    async def async_refresh_container(self, container_id: str, echo: bool = False) -> None:
        """Refetch one list after a realtime message."""
        async with self.lock:
            try:
                items = await self._fetch_items(container_id)
            except RecipeSageError as err:
                _LOGGER.debug("Could not refresh a %s: %s", self.kind, err)
                return
            if self.data is None:
                return
            if not echo and container_id in self.data.items:
                self._fire_external(container_id, self.data.items[container_id], items)
            self._set_items(container_id, items)

    @callback
    def apply(self, container_id: str, items: list[I]) -> None:
        """The items right after one of our own writes (called by the gateway, holding `lock`)."""
        if self.data is not None and container_id in self.data.containers:
            self._set_items(container_id, items)

    @callback
    def _set_items(self, container_id: str, items: list[I]) -> None:
        assert self.data is not None
        self.async_set_updated_data(
            ListData(containers=self.data.containers, items={**self.data.items, container_id: items})
        )

    @callback
    def _fire_external(self, container_id: str, old: list[I], new: list[I]) -> None:
        diff = diff_items(
            {i.id: i.fields() for i in self._comparable(old)}, {i.id: i.fields() for i in self._comparable(new)}
        )
        if not any(diff.values()):
            return
        self.hass.bus.async_fire(
            self.event,
            {
                "config_entry_id": self.config_entry.entry_id,
                "kind": self.kind,
                "container_id": container_id,
                "origin": "external",
                "action": "sync",
                **diff,
            },
        )

    # HA-only order

    def positions(self, container_id: str) -> dict[str, int]:
        """Item ID -> its place in the HA-only order. Items never moved aren't in it."""
        return {item_id: n for n, item_id in enumerate(self._order.get(container_id, []))}

    @callback
    def set_order(self, container_id: str, order: list[str]) -> None:
        """Keep this order of items (HA only) and tell listeners."""
        self._order[container_id] = order
        self._order_store.async_delay_save(lambda: self._order, 5)
        self.async_update_listeners()
