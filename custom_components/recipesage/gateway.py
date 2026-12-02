"""The single write path (docs/decisions/0003 and 0004).

Every change to a shopping list or meal plan, whatever started it (a
service, an entity, the card or an undo), goes through `WriteGateway`:

1. permission check;
2. refetch, and refuse if an item changed since the caller saw it;
3. the smallest API call that does the job, tagged with a new `reference`;
4. refetch, to learn new item IDs and the after-state;
5. journal entry (audit log and undo data) and a change event.

Lists and plans themselves are never created or deleted; only their items.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import contextlib
from dataclasses import dataclass
from datetime import date, timedelta
import logging
import time
from typing import Any, Protocol
import uuid

from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.util import dt as dt_util

from .api import RecipeSageClient, RecipeSageError
from .audit import (
    ACTION_ADD,
    ACTION_DELETE,
    ACTION_UNDO,
    ACTION_UPDATE,
    RESULT_DENIED,
    RESULT_DONE,
    RESULT_FAILED,
    RESULT_REFUSED,
    RESULT_UNDONE,
    AuditJournal,
)
from .const import DOMAIN, EVENT_MEAL_PLAN_CHANGED, EVENT_SHOPPING_LIST_CHANGED, KIND_MEAL_PLAN, KIND_SHOPPING_LIST
from .coordinator import RecipeSageConfigEntry
from .permissions import NotAllowed, async_is_allowed

_LOGGER = logging.getLogger(__name__)

ECHO_TTL = 300  # seconds a reference is remembered for recognising our own realtime echoes

# Meal plan items are fetched by date range. Writes look this far around today.
MEAL_PLAN_PAST = timedelta(days=180)
MEAL_PLAN_FUTURE = timedelta(days=400)


def meal_plan_window(today: date | None = None) -> tuple[date, date]:
    """The dates (inclusive) the integration reads and writes meal plan items in (decision 0003)."""
    today = today or dt_util.now().date()
    return today - MEAL_PLAN_PAST, today + MEAL_PLAN_FUTURE


class Conflict(HomeAssistantError):
    """An item changed (or vanished) since the caller last saw it."""

    def __init__(self, titles: list[str]) -> None:
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="conflict",
            translation_placeholders={"items": ", ".join(titles) or "an item"},
        )


class EchoTracker:
    """Remembers the `reference` of each write, so realtime messages about our own writes can be recognised."""

    def __init__(self) -> None:
        self._seen: dict[str, float] = {}

    def add(self, reference: str) -> None:
        now = time.monotonic()
        self._seen = {ref: at for ref, at in self._seen.items() if now - at < ECHO_TTL}
        self._seen[reference] = now

    def is_echo(self, reference: str | None) -> bool:
        return reference is not None and time.monotonic() - self._seen.get(reference, -ECHO_TTL) < ECHO_TTL


Fields = dict[str, Any]


class SyncTarget(Protocol):
    """A coordinator that mirrors one kind of list (see `WriteGateway.register_sync`)."""

    lock: asyncio.Lock

    def apply(self, container_id: str, items: list[Any]) -> None:
        """Take the items as they are right after a write."""


@dataclass(frozen=True, slots=True)
class _Kind:
    """How to read and write one kind of item."""

    name: str
    event: str
    fetch: Callable[[str], Awaitable[list[Any]]]
    create: Callable[[str, list[Fields], str], Awaitable[None]]
    update: Callable[[str, dict[str, Fields], str], Awaitable[None]]
    delete: Callable[[str, list[str], str], Awaitable[None]]
    full_replace: bool


def diff_items(before: dict[str, Fields], after: dict[str, Fields]) -> dict[str, list[Any]]:
    """Added, removed and changed items between two snapshots (id -> fields)."""
    return {
        "added": [{"id": i, **after[i]} for i in after if i not in before],
        "removed": [{"id": i, **before[i]} for i in before if i not in after],
        "changed": [
            {"id": i, "before": before[i], "after": after[i]} for i in after if i in before and before[i] != after[i]
        ],
    }


class WriteGateway:
    """Checks, performs, journals and announces every write for one account."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RecipeSageConfigEntry,
        client: RecipeSageClient,
        journal: AuditJournal,
        echoes: EchoTracker,
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._journal = journal
        self._echoes = echoes
        self._kinds = {
            KIND_SHOPPING_LIST: _Kind(
                KIND_SHOPPING_LIST,
                EVENT_SHOPPING_LIST_CHANGED,
                client.get_shopping_list_items,
                client.create_shopping_list_items,
                client.update_shopping_list_items,
                client.delete_shopping_list_items,
                full_replace=False,
            ),
            KIND_MEAL_PLAN: _Kind(
                KIND_MEAL_PLAN,
                EVENT_MEAL_PLAN_CHANGED,
                self._fetch_meal_plan_items,
                client.create_meal_plan_items,
                client.update_meal_plan_items,
                client.delete_meal_plan_items,
                full_replace=True,
            ),
        }
        self._client = client
        self._sync: dict[str, SyncTarget] = {}

    async def _fetch_meal_plan_items(self, plan_id: str) -> list[Any]:
        start, end = meal_plan_window()
        return await self._client.get_meal_plan_items(plan_id, start.isoformat(), end.isoformat())

    # Public operations

    def register_sync(self, kind: str, target: SyncTarget) -> None:
        """Let a coordinator see each write's result, and keep its refreshes from overlapping writes."""
        self._sync[kind] = target

    async def async_add(
        self, kind: str, container_id: str, items: list[Fields], context: Context | None
    ) -> dict[str, Any]:
        """Add items. Returns `journal_id` and `created_ids` (the new items, as far as they can be identified)."""
        result = await self._write(kind, container_id, ACTION_ADD, context, items=items)
        return {"journal_id": result["journal"]["id"], "created_ids": result["created_ids"]}

    async def async_update(
        self,
        kind: str,
        container_id: str,
        changes: dict[str, Fields],
        context: Context | None,
        expected: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Change only the given fields of the given items. `expected` maps item ID to the `updated_at` the caller saw."""
        result = await self._write(kind, container_id, ACTION_UPDATE, context, changes=changes, expected=expected)
        return {"journal_id": result["journal"]["id"]}

    async def async_delete(
        self,
        kind: str,
        container_id: str,
        item_ids: list[str],
        context: Context | None,
        expected: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        result = await self._write(kind, container_id, ACTION_DELETE, context, item_ids=item_ids, expected=expected)
        return {"journal_id": result["journal"]["id"]}

    async def async_check_allowed(self, kind: str, context: Context | None) -> None:
        """Raise unless the caller may change this kind of list (for HA-only changes, such as reordering)."""
        if not await async_is_allowed(self._hass, self._entry, context.user_id if context else None, kind):
            raise NotAllowed(kind)

    async def async_undo(self, journal_id: str | None, context: Context | None) -> dict[str, Any]:
        """Undo one journaled change (or the caller's last one). Returns the new journal entry."""
        user_id = context.user_id if context else None
        original = self._journal.get(journal_id) if journal_id else self._journal.last_undoable(user_id)
        if original is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nothing_to_undo")
        if original["action"] == ACTION_UNDO:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="cannot_undo_undo")
        if original["result"] != RESULT_DONE:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_undoable")
        if original["action"] == ACTION_ADD and not original["after"]:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_undoable")
        result = await self._write(original["kind"], original["container_id"], ACTION_UNDO, context, undo_of=original)
        self._journal.update(original["id"], result=RESULT_UNDONE, undone_by=result["journal"]["id"])
        return result["journal"]

    # The write path

    async def _write(
        self, kind_name: str, container_id: str, action: str, context: Context | None, **op: Any
    ) -> dict[str, Any]:
        kind = self._kinds[kind_name]
        user_id = context.user_id if context else None
        user = await self._hass.auth.async_get_user(user_id) if user_id else None
        record = {
            "kind": kind_name,
            "container_id": container_id,
            "action": action,
            "user_id": user_id,
            "user_name": user.name if user else None,
        }
        if action == ACTION_UNDO:
            record["undo_of"] = op["undo_of"]["id"]

        # 1. Permission.
        if not await async_is_allowed(self._hass, self._entry, user_id, kind_name):
            self._journal.add(**record, result=RESULT_DENIED, before={}, after={})
            raise NotAllowed(kind_name)

        sync = self._sync.get(kind_name)
        async with sync.lock if sync else contextlib.nullcontext():
            # 2. Refetch and check for conflicts.
            before_items = {item.id: item for item in await self._call(kind.fetch, container_id)}
            try:
                plan = self._plan(kind, container_id, action, before_items, op)
            except Conflict:
                self._journal.add(**record, result=RESULT_REFUSED, before={}, after={})
                raise

            # 3. Write.
            reference = str(uuid.uuid4())
            self._echoes.add(reference)
            try:
                for step in plan["steps"]:
                    await step(reference)
            except RecipeSageError as err:
                self._journal.add(**record, result=RESULT_FAILED, before=plan["before"], after={}, reference=reference)
                raise self._failed(err) from err

            # 4. Refetch for new IDs and the after-state.
            fetched = await self._call(kind.fetch, container_id)
            after_items = {item.id: item for item in fetched}
            created_ids = self._match_created(before_items, after_items, plan["created_titles"])
            touched = set(plan["touched"]) | set(created_ids)
            before = plan["before"]
            after = {
                i: {**after_items[i].fields(), "updated_at": after_items[i].updated_at}
                for i in touched
                if i in after_items
            }

            # 5. Journal, then hand the items to the coordinator, so entities and the card
            # update at once (already knowing who made the change) and it isn't mistaken
            # for an outside change. Then the event.
            journal = self._journal.add(
                **record, result=RESULT_DONE, before=before, after=after, fields=plan["fields"], reference=reference
            )
            if sync:
                sync.apply(container_id, fetched)
        self._hass.bus.async_fire(
            kind.event,
            {
                "config_entry_id": self._entry.entry_id,
                "kind": kind_name,
                "container_id": container_id,
                "origin": "ha",
                "action": action,
                "journal_id": journal["id"],
                **diff_items(before, {i: {k: v for k, v in f.items() if k != "updated_at"} for i, f in after.items()}),
            },
            context=context,
        )
        return {"journal": journal, "created_ids": created_ids}

    def _plan(
        self, kind: _Kind, container_id: str, action: str, current: dict[str, Any], op: dict[str, Any]
    ) -> dict[str, Any]:
        """Work out the API calls for this write, refusing if items changed since the caller saw them.

        Returns `before` (full fields of the items about to change), `touched`
        (their IDs), `fields` (which fields an update changes, per item),
        `created_titles` and `steps` (callables taking the reference).
        """

        def check(item_ids: list[str], expected: dict[str, str] | None) -> None:
            missing = [i for i in item_ids if i not in current]
            changed = [i for i, seen in (expected or {}).items() if i in current and current[i].updated_at != seen]
            if missing or changed:
                raise Conflict([current[i].title for i in changed] + ["an item that no longer exists"] * bool(missing))

        def full(item_ids: list[str]) -> dict[str, Fields]:
            return {i: current[i].fields() for i in item_ids}

        def update_step(changes: dict[str, Fields]) -> Callable[[str], Awaitable[None]]:
            if kind.full_replace:
                # The API replaces whole items, so send every field (decision 0003).
                payload = {i: {**current[i].fields(), **fields} for i, fields in changes.items()}
            else:
                payload = changes
            return lambda ref: kind.update(container_id, payload, ref)

        if action == ACTION_ADD:
            items = op["items"]
            return {
                "before": {},
                "touched": [],
                "fields": {},
                "created_titles": [item["title"] for item in items],
                "steps": [lambda ref: kind.create(container_id, items, ref)],
            }
        if action == ACTION_UPDATE:
            changes: dict[str, Fields] = op["changes"]
            check(list(changes), op.get("expected"))
            return {
                "before": full(list(changes)),
                "touched": list(changes),
                "fields": {i: sorted(f) for i, f in changes.items()},
                "created_titles": [],
                "steps": [update_step(changes)],
            }
        if action == ACTION_DELETE:
            item_ids: list[str] = op["item_ids"]
            check(item_ids, op.get("expected"))
            return {
                "before": full(item_ids),
                "touched": item_ids,
                "fields": {},
                "created_titles": [],
                "steps": [lambda ref: kind.delete(container_id, item_ids, ref)],
            }

        # Undo: the inverse of the original change, refused if anything it touched has changed since.
        original = op["undo_of"]
        after: dict[str, Fields] = original["after"]
        if original["action"] == ACTION_DELETE:
            items = list(original["before"].values())
            return {
                "before": {},
                "touched": [],
                "fields": {},
                "created_titles": [item["title"] for item in items],
                "steps": [lambda ref: kind.create(container_id, items, ref)],
            }
        item_ids = list(after)
        check(item_ids, {i: f["updated_at"] for i, f in after.items()})
        if original["action"] == ACTION_ADD:
            return {
                "before": full(item_ids),
                "touched": item_ids,
                "fields": {},
                "created_titles": [],
                "steps": [lambda ref: kind.delete(container_id, item_ids, ref)],
            }
        restore: dict[str, Fields] = {}
        for i in item_ids:
            fields = {k: original["before"][i][k] for k in original["fields"].get(i, [])}
            if not kind.full_replace and fields.get("category") is None:
                # The API can't clear a category, only replace it; leave it as it is.
                fields.pop("category", None)
            if fields:
                restore[i] = fields
        return {
            "before": full(list(restore)),
            "touched": list(restore),
            "fields": {i: sorted(f) for i, f in restore.items()},
            "created_titles": [],
            "steps": [update_step(restore)] if restore else [],
        }

    async def _call(self, fetch: Callable[[str], Awaitable[list[Any]]], container_id: str) -> list[Any]:
        try:
            return await fetch(container_id)
        except RecipeSageError as err:
            raise self._failed(err) from err

    @staticmethod
    def _failed(err: RecipeSageError) -> HomeAssistantError:
        return HomeAssistantError(
            translation_domain=DOMAIN, translation_key="request_failed", translation_placeholders={"error": str(err)}
        )

    @staticmethod
    def _match_created(before: dict[str, Any], after: dict[str, Any], titles: list[str]) -> list[str]:
        """New items whose titles match what was created (other clients may have added items meanwhile)."""
        wanted = list(titles)
        created = []
        for item_id, item in after.items():
            if item_id not in before and item.title in wanted:
                wanted.remove(item.title)
                created.append(item_id)
        return created
