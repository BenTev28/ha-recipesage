"""Meal plans as calendars (phase 5).

Each meal plan is a read-only calendar of all-day events, one per item,
titled "Meal: item". It's read-only on purpose: Home Assistant's calendar
panel changes events without saying which user is acting, so the
integration couldn't check permissions or record who made the change
(docs/decisions/0006). Changes go through the `recipesage.*_meal_plan_*`
services and the card, which do know the user.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import RecipeSageError
from .const import DOMAIN, KIND_MEAL_PLAN
from .coordinator import RecipeSageConfigEntry
from .entity import device_info
from .meal_plans import MealPlanCoordinator, meal_label
from .models import MealPlanItem

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: RecipeSageConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.meal_plans
    if coordinator is None:
        return
    known: set[str] = set()

    @callback
    def add_new_plans() -> None:
        new = [plan_id for plan_id in coordinator.data.containers if plan_id not in known]
        known.update(new)
        async_add_entities(MealPlanCalendar(coordinator, plan_id) for plan_id in new)

    add_new_plans()
    entry.async_on_unload(coordinator.async_add_listener(add_new_plans))


def describe(item: MealPlanItem, last_editor: str | None) -> str | None:
    """The event description: notes, the linked recipe, who added it, and who last changed it in HA."""
    parts = []
    if item.notes:
        parts.append(item.notes)
    if item.recipe_title and item.recipe_title != item.title:
        parts.append(f"Recipe: {item.recipe_title}")
    if item.created_by:
        parts.append(f"Added by {item.created_by}")
    if last_editor:
        parts.append(f"Last changed in Home Assistant by {last_editor}")
    return "\n".join(parts) or None


class MealPlanCalendar(CoordinatorEntity[MealPlanCoordinator], CalendarEntity):
    """One RecipeSage meal plan."""

    _attr_has_entity_name = True
    _attr_translation_key = "meal_plan"

    def __init__(self, coordinator: MealPlanCoordinator, plan_id: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.plan_id = plan_id
        self._attr_unique_id = f"{entry.entry_id}_meal_plan_{plan_id}"
        self._attr_device_info = device_info(entry)
        self._attr_name = coordinator.data.containers[plan_id].title

    @property
    def available(self) -> bool:
        return super().available and self.plan_id in self.coordinator.data.containers

    @property
    def _runtime(self):
        return self.coordinator.config_entry.runtime_data

    def _event(self, item: MealPlanItem) -> CalendarEvent:
        day = date.fromisoformat(item.date)
        return CalendarEvent(
            start=day,
            end=day + timedelta(days=1),
            summary=f"{meal_label(item.meal)}: {item.title}",
            description=describe(item, self._runtime.journal.last_editor(item.id)),
            uid=item.id,
        )

    @property
    def event(self) -> CalendarEvent | None:
        """Today's first item, or else the next one."""
        today = dt_util.now().date().isoformat()
        upcoming = self.coordinator.ordered_items(self.plan_id, start=today)
        return self._event(upcoming[0]) if upcoming else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "meal_plan_id": self.plan_id,
            "meals": list(self.coordinator.plan(self.plan_id).meal_options),
        }

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        first = dt_util.as_local(start_date).date()
        # The end is exclusive: an all-day event on the end date itself isn't in range.
        last = (dt_util.as_local(end_date) - timedelta(microseconds=1)).date()
        if self.coordinator.in_window(first, last):
            items = self.coordinator.ordered_items(self.plan_id, first.isoformat(), last.isoformat())
        else:
            # Outside what the integration mirrors: ask RecipeSage (read-only).
            try:
                fetched = await self.coordinator.client.get_meal_plan_items(
                    self.plan_id, first.isoformat(), last.isoformat()
                )
            except RecipeSageError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="request_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            index = self.coordinator.meal_index
            items = sorted(fetched, key=lambda i: (i.date, index(self.plan_id, i.meal), i.title.casefold()))
        return [self._event(item) for item in items]

    # recipesage.* entity services. Each runs through the write gateway as the caller.

    async def async_service_add_item(
        self,
        date: date,
        meal: str,
        recipe: str | None = None,
        title: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        meal = self.coordinator.check_meal(self.plan_id, meal)
        recipe_id = None
        if recipe:
            recipe_id, recipe_title = await self._runtime.recipes.async_resolve_recipe(recipe)
            title = title or recipe_title
        if not title:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="recipe_or_title")
        item = {"title": title, "date": date.isoformat(), "meal": meal, "recipe_id": recipe_id, "notes": notes or ""}
        return await self._runtime.gateway.async_add(KIND_MEAL_PLAN, self.plan_id, [item], self._context)

    async def async_service_update_item(
        self,
        item: str,
        item_date: date | None = None,
        date: date | None = None,
        meal: str | None = None,
        title: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        current = self.coordinator.find(self.plan_id, item, item_date.isoformat() if item_date else None)
        changes: dict[str, Any] = {}
        if date is not None and date.isoformat() != current.date:
            changes["date"] = date.isoformat()
        if meal is not None:
            meal = self.coordinator.check_meal(self.plan_id, meal)
            # Items can spell a meal differently from the plan ("dinner" vs "Dinner"); that isn't a move.
            if meal.casefold() != current.meal.casefold():
                changes["meal"] = meal
        if title is not None and title != current.title:
            changes["title"] = title
        if notes is not None and notes != current.notes:
            changes["notes"] = notes
        if date is None and meal is None and title is None and notes is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nothing_to_change")
        if not changes:
            return {"journal_id": None}
        return await self._runtime.gateway.async_update(
            KIND_MEAL_PLAN, self.plan_id, {current.id: changes}, self._context, {current.id: current.updated_at}
        )

    async def async_service_delete_items(self, items: list[str], date: date | None = None) -> dict[str, Any]:
        on = date.isoformat() if date else None
        found: dict[str, MealPlanItem] = {}
        for ref in items:
            item = self.coordinator.find(self.plan_id, ref, on, exclude=set(found))
            found[item.id] = item
        return await self._runtime.gateway.async_delete(
            KIND_MEAL_PLAN, self.plan_id, list(found), self._context, {i: f.updated_at for i, f in found.items()}
        )

    async def async_service_reorder_items(self, date: date, meal: str, items: list[str]) -> None:
        await self._runtime.gateway.async_check_allowed(KIND_MEAL_PLAN, self._context)
        meal = self.coordinator.check_meal(self.plan_id, meal)
        on = date.isoformat()
        ids: list[str] = []
        for ref in items:
            ids.append(self.coordinator.find(self.plan_id, ref, on, meal, exclude=set(ids)).id)
        self.coordinator.reorder(self.plan_id, on, meal, ids)
