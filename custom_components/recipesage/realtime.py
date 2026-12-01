"""Realtime listener for RecipeSage's websocket (`/grip/ws`).

RecipeSage only says *that* a shopping list or meal plan changed (with the
`reference` of the write); listeners refetch. Messages carrying a reference
this integration just used are flagged as echoes of its own writes.

The websocket URL carries the session token as a query parameter, so it is
never logged, and connection errors are logged by type only.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
import json
import logging
import random
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from yarl import URL

from .const import SIGNAL_MEAL_PLAN_UPDATED, SIGNAL_REALTIME_STATE, SIGNAL_SHOPPING_LIST_UPDATED
from .gateway import EchoTracker

_LOGGER = logging.getLogger(__name__)

HEARTBEAT = 30
FIRST_RETRY = (1, 11)  # seconds, random, like RecipeSage's own apps
MAX_RETRY = 300

type Connector = Callable[[], AbstractAsyncContextManager[aiohttp.ClientWebSocketResponse]]


class RealtimeListener:
    """Keeps one websocket open per account and turns its messages into dispatcher signals."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        connect: Connector,
        echoes: EchoTracker,
        on_auth_error: Callable[[], Any] | None = None,
    ) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self._connect = connect
        self._echoes = echoes
        self._on_auth_error = on_auth_error
        self._task: asyncio.Task[None] | None = None
        self._sleep = asyncio.sleep  # replaceable in tests
        self.connected = False

    @staticmethod
    def connector(session: aiohttp.ClientSession, websocket_url: str, token: str) -> Connector:
        url = URL(websocket_url).with_query(token=token)
        return lambda: session.ws_connect(url, heartbeat=HEARTBEAT)

    def start(self) -> None:
        self._task = self._hass.async_create_background_task(self._run(), f"recipesage realtime {self._entry_id}")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        self._set_connected(False)

    @callback
    def _set_connected(self, connected: bool) -> None:
        if connected != self.connected:
            self.connected = connected
            async_dispatcher_send(self._hass, SIGNAL_REALTIME_STATE.format(self._entry_id), connected)

    async def _run(self) -> None:
        delay = random.uniform(*FIRST_RETRY)
        while True:
            try:
                async with self._connect() as ws:
                    self._set_connected(True)
                    delay = random.uniform(*FIRST_RETRY)
                    _LOGGER.debug("Realtime connection open")
                    async for message in ws:
                        if message.type == aiohttp.WSMsgType.TEXT:
                            self.handle(message.data)
                        elif message.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                            break
            except asyncio.CancelledError:
                raise
            except aiohttp.WSServerHandshakeError as err:
                # Don't log `err` itself: its text includes the URL, which carries the token.
                _LOGGER.debug("Realtime connection refused (HTTP %s)", err.status)
                if err.status == 401 and self._on_auth_error:
                    self._on_auth_error()
            except (aiohttp.ClientError, TimeoutError, OSError) as err:
                _LOGGER.debug("Realtime connection failed: %s", type(err).__name__)
            self._set_connected(False)
            await self._sleep(delay)
            delay = min(MAX_RETRY, delay * 2)

    @callback
    def handle(self, raw: str) -> None:
        """Dispatch one websocket message."""
        try:
            message = json.loads(raw)
            kind, data = message["type"], message.get("data") or {}
        except (ValueError, KeyError, TypeError):
            return
        echo = self._echoes.is_echo(data.get("reference"))
        if kind == "shoppinglist:updated" and data.get("shoppingListId"):
            async_dispatcher_send(
                self._hass, SIGNAL_SHOPPING_LIST_UPDATED.format(self._entry_id), data["shoppingListId"], echo
            )
        elif kind == "mealplan:updated" and data.get("mealPlanId"):
            async_dispatcher_send(self._hass, SIGNAL_MEAL_PLAN_UPDATED.format(self._entry_id), data["mealPlanId"], echo)
