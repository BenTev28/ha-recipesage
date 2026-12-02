"""Shopping lists as to-do lists (phase 4).

Every change goes through the write gateway, so permissions, conflict
checks, the change history and undo apply to the built-in to-do card and
`todo.*` actions as much as to the integration's own services and card.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, KIND_SHOPPING_LIST
from .coordinator import RecipeSageConfigEntry
from .entity import device_info
from .models import ShoppingListItem
from .shopping import ShoppingListCoordinator, display_category

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: RecipeSageConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.shopping
    if coordinator is None:
        return
    known: set[str] = set()

    @callback
    def add_new_lists() -> None:
        new = [list_id for list_id in coordinator.data.containers if list_id not in known]
        known.update(new)
        async_add_entities(ShoppingListTodo(coordinator, list_id) for list_id in new)

    add_new_lists()
    entry.async_on_unload(coordinator.async_add_listener(add_new_lists))


def describe(item: ShoppingListItem, last_editor: str | None) -> str | None:
    """The to-do item description: category, who added it, and who last changed it in HA."""
    parts = []
    if category := display_category(item.category):
        parts.append(category)
    if item.created_by:
        parts.append(f"Added by {item.created_by}")
    if last_editor:
        parts.append(f"Last changed in Home Assistant by {last_editor}")
    return " · ".join(parts) or None


class ShoppingListTodo(CoordinatorEntity[ShoppingListCoordinator], TodoListEntity):
    """One RecipeSage shopping list."""

    _attr_has_entity_name = True
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.MOVE_TODO_ITEM
    )

    def __init__(self, coordinator: ShoppingListCoordinator, list_id: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.list_id = list_id
        self._attr_unique_id = f"{entry.entry_id}_shopping_{list_id}"
        self._attr_device_info = device_info(entry)
        self._attr_name = coordinator.data.containers[list_id].title

    @property
    def available(self) -> bool:
        return super().available and self.list_id in self.coordinator.data.containers

    @property
    def _runtime(self):
        return self.coordinator.config_entry.runtime_data

    @property
    def todo_items(self) -> list[TodoItem]:
        journal = self._runtime.journal
        return [
            TodoItem(
                uid=item.id,
                summary=item.title,
                status=TodoItemStatus.COMPLETED if item.completed else TodoItemStatus.NEEDS_ACTION,
                description=describe(item, journal.last_editor(item.id)),
            )
            for item in self.coordinator.ordered_items(self.list_id)
        ]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"shopping_list_id": self.list_id}

    def items(self) -> dict[str, ShoppingListItem]:
        return {item.id: item for item in self.coordinator.data.items.get(self.list_id, [])}

    def resolve(self, refs: list[str], *, prefer_unchecked: bool = True) -> list[ShoppingListItem]:
        """Find items by ID or (case-insensitive) title. A title picks one matching item."""
        items = self.coordinator.ordered_items(self.list_id)
        if prefer_unchecked:
            items = sorted(items, key=lambda i: i.completed)
        found: list[ShoppingListItem] = []
        for ref in refs:
            match = next((i for i in items if i.id == ref), None) or next(
                (i for i in items if i.title.casefold() == ref.strip().casefold() and i not in found), None
            )
            if match is None:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="unknown_item", translation_placeholders={"item": ref}
                )
            found.append(match)
        return found

    # Built-in to-do actions

    async def async_create_todo_item(self, item: TodoItem) -> None:
        await self.async_add_items(
            [{"title": item.summary or "", "completed": item.status == TodoItemStatus.COMPLETED}]
        )

    async def async_update_todo_item(self, item: TodoItem) -> None:
        current = self.items().get(item.uid or "")
        if current is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_item",
                translation_placeholders={"item": item.uid or ""},
            )
        changes: dict[str, Any] = {}
        if item.summary is not None and item.summary != current.title:
            changes["title"] = item.summary
        if item.status is not None and (item.status == TodoItemStatus.COMPLETED) != current.completed:
            changes["completed"] = item.status == TodoItemStatus.COMPLETED
        if changes:
            await self._runtime.gateway.async_update(
                KIND_SHOPPING_LIST, self.list_id, {current.id: changes}, self._context, {current.id: current.updated_at}
            )

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        items = self.items()
        await self._runtime.gateway.async_delete(
            KIND_SHOPPING_LIST, self.list_id, uids, self._context, {u: items[u].updated_at for u in uids if u in items}
        )

    async def async_move_todo_item(self, uid: str, previous_uid: str | None = None) -> None:
        # Order lives only in Home Assistant: RecipeSage has no order field (docs/usage.md).
        self.coordinator.move(self.list_id, uid, previous_uid)

    # recipesage.* entity services

    async def async_add_items(self, items: list[Any]) -> dict[str, Any]:
        payload = [{"title": i, "recipe_id": None} if isinstance(i, str) else {"recipe_id": None, **i} for i in items]
        return await self._runtime.gateway.async_add(KIND_SHOPPING_LIST, self.list_id, payload, self._context)

    async def async_service_update_item(
        self, item: str, title: str | None = None, completed: bool | None = None, category: str | None = None
    ) -> dict[str, Any]:
        (current,) = self.resolve([item], prefer_unchecked=False)
        changes = {
            k: v for k, v in {"title": title, "completed": completed, "category": category}.items() if v is not None
        }
        if not changes:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nothing_to_change")
        return await self._runtime.gateway.async_update(
            KIND_SHOPPING_LIST, self.list_id, {current.id: changes}, self._context, {current.id: current.updated_at}
        )

    async def async_service_check_items(self, items: list[str], checked: bool = True) -> dict[str, Any]:
        found = [i for i in self.resolve(items, prefer_unchecked=checked) if i.completed != checked]
        if not found:
            return {"journal_id": None}
        return await self._runtime.gateway.async_update(
            KIND_SHOPPING_LIST,
            self.list_id,
            {i.id: {"completed": checked} for i in found},
            self._context,
            {i.id: i.updated_at for i in found},
        )

    async def async_service_delete_items(self, items: list[str] | None = None, checked: bool = False) -> dict[str, Any]:
        found = self.resolve(items, prefer_unchecked=False) if items else []
        if checked:
            found += [i for i in self.items().values() if i.completed and i not in found]
        if not found:
            return {"journal_id": None}
        return await self._runtime.gateway.async_delete(
            KIND_SHOPPING_LIST, self.list_id, [i.id for i in found], self._context, {i.id: i.updated_at for i in found}
        )
