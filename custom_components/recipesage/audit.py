"""Audit journal: every write the integration makes, kept for the audit log and undo.

Stored per account in `.storage/recipesage.audit.<entry id>`. Holds item
fields (titles, dates and so on) and HA user IDs, never tokens, passwords
or URLs (docs/decisions/0004).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.ulid import ulid_now

from .const import DOMAIN

STORAGE_VERSION = 1
SAVE_DELAY = 5

RESULT_DONE = "done"
RESULT_UNDONE = "undone"
RESULT_REFUSED = "refused"
RESULT_DENIED = "denied"
RESULT_FAILED = "failed"

ACTION_ADD = "add"
ACTION_UPDATE = "update"
ACTION_DELETE = "delete"
ACTION_UNDO = "undo"


class AuditJournal:
    """Newest entries last. Pruned by count and age whenever one is added."""

    def __init__(self, hass: HomeAssistant, entry_id: str, max_entries: int, retention_days: int) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.audit.{entry_id}")
        self._entries: list[dict[str, Any]] = []
        self._max = max_entries
        self._retention = timedelta(days=retention_days)

    async def async_load(self) -> None:
        data = await self._store.async_load()
        self._entries = list(data.get("entries", [])) if data else []
        self._prune()

    async def async_remove(self) -> None:
        await self._store.async_remove()

    def _prune(self) -> None:
        cutoff = (dt_util.utcnow() - self._retention).isoformat()
        self._entries = [e for e in self._entries if e["time"] >= cutoff][-self._max :]

    def _save(self) -> None:
        self._store.async_delay_save(lambda: {"entries": self._entries}, SAVE_DELAY)

    def add(self, **fields: Any) -> dict[str, Any]:
        entry = {"id": ulid_now(), "time": dt_util.utcnow().isoformat(), **fields}
        self._entries.append(entry)
        self._prune()
        self._save()
        return entry

    def update(self, journal_id: str, **changes: Any) -> None:
        if (entry := self.get(journal_id)) is not None:
            entry.update(changes)
            self._save()

    def get(self, journal_id: str) -> dict[str, Any] | None:
        return next((e for e in self._entries if e["id"] == journal_id), None)

    def entries(self, limit: int = 50, kind: str | None = None) -> list[dict[str, Any]]:
        """Newest first."""
        matching = [e for e in reversed(self._entries) if kind is None or e.get("kind") == kind]
        return matching[:limit]

    def last_undoable(self, user_id: str | None) -> dict[str, Any] | None:
        """The caller's most recent change that can still be undone."""
        return next(
            (
                e
                for e in reversed(self._entries)
                if e.get("user_id") == user_id and e.get("result") == RESULT_DONE and e.get("action") != ACTION_UNDO
            ),
            None,
        )

    def last_editor(self, item_id: str) -> str | None:
        """Name of the HA user who last changed this item through HA (HA-only attribution)."""
        for entry in reversed(self._entries):
            if entry.get("result") == RESULT_DONE and item_id in entry.get("after", {}):
                return entry.get("user_name") or ("automation" if entry.get("user_id") is None else None)
        return None
