"""Meal plans: a coordinator mirroring every plan the account can see (phase 5).

Meal plan items can only be fetched by date range, so the coordinator mirrors
the same window the write gateway uses (`gateway.meal_plan_window`): about six
months back and a year ahead. Polling, realtime refreshes and external-change
events come from `lists.ItemListCoordinator`.

RecipeSage sorts a day's items by meal only. The order of items within one
day and meal is kept in Home Assistant (docs/decisions/0006).
"""

from __future__ import annotations

from datetime import date

from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_MEAL_PLAN_CHANGED, KIND_MEAL_PLAN, SIGNAL_MEAL_PLAN_UPDATED
from .gateway import meal_plan_window
from .lists import ItemListCoordinator
from .models import MealPlan, MealPlanItem


def meal_label(meal: str) -> str:
    """How a meal is shown: RecipeSage's default meals are lowercase ("dinner")."""
    return meal[:1].upper() + meal[1:]


class MealPlanCoordinator(ItemListCoordinator[MealPlan, MealPlanItem]):
    """Every meal plan of one account, with the items inside the window."""

    kind = KIND_MEAL_PLAN
    event = EVENT_MEAL_PLAN_CHANGED
    signal = SIGNAL_MEAL_PLAN_UPDATED
    order_key = "meal_plan_order"

    async def _fetch_containers(self) -> list[MealPlan]:
        return await self.client.get_meal_plans()

    async def _fetch_items(self, container_id: str) -> list[MealPlanItem]:
        start, end = meal_plan_window()
        return await self.client.get_meal_plan_items(container_id, start.isoformat(), end.isoformat())

    def _comparable(self, items: list[MealPlanItem]) -> list[MealPlanItem]:
        # The window moves at midnight; an item leaving it hasn't been removed.
        start, end = meal_plan_window()
        return [i for i in items if start.isoformat() <= i.date <= end.isoformat()]

    # Reading

    def plan(self, plan_id: str) -> MealPlan:
        return self.data.containers[plan_id]

    def meal_index(self, plan_id: str, meal: str) -> int:
        """Where a meal sorts within a day: the plan's own order; unknown meals last."""
        options = [m.casefold() for m in self.plan(plan_id).meal_options]
        try:
            return options.index(meal.casefold())
        except ValueError:
            return len(options)

    def ordered_items(self, plan_id: str, start: str | None = None, end: str | None = None) -> list[MealPlanItem]:
        """Items by date, then meal, then the HA-only order. `start`/`end` (YYYY-MM-DD) are inclusive."""
        items = [
            i
            for i in (self.data.items.get(plan_id, []) if self.data else [])
            if (start is None or i.date >= start) and (end is None or i.date <= end)
        ]
        position = self.positions(plan_id)
        return sorted(
            items,
            key=lambda i: (
                i.date,
                self.meal_index(plan_id, i.meal),
                i.meal.casefold(),
                position.get(i.id, len(position)),
                i.title.casefold(),
            ),
        )

    def in_window(self, start: date, end: date) -> bool:
        """Whether the mirror covers these dates (inclusive)."""
        first, last = meal_plan_window()
        return first <= start and end <= last

    # Validation and lookup, shared by the services and the card commands

    def check_meal(self, plan_id: str, meal: str) -> str:
        """The plan's own spelling of `meal` (any letter case), or an error listing the plan's meals."""
        options = self.plan(plan_id).meal_options
        for option in options:
            if option.casefold() == meal.strip().casefold():
                return option
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unknown_meal",
            translation_placeholders={"meal": meal, "meals": ", ".join(options)},
        )

    def find(
        self,
        plan_id: str,
        ref: str,
        on: str | None = None,
        meal: str | None = None,
        exclude: set[str] | frozenset[str] = frozenset(),
    ) -> MealPlanItem:
        """An item by ID, or by title (any letter case).

        A title can match items on several days. `on` (YYYY-MM-DD) and `meal`
        narrow it down; otherwise the nearest upcoming match wins (today or
        later), then the most recent past one. Items in `exclude` (already
        picked) are skipped when matching titles.
        """
        items = [i for i in self.ordered_items(plan_id) if i.id == ref or i.id not in exclude]
        if match := next((i for i in items if i.id == ref), None):
            return match
        wanted = ref.strip().casefold()
        matches = [
            i
            for i in items
            if i.title.casefold() == wanted
            and (on is None or i.date == on)
            and (meal is None or i.meal.casefold() == meal.casefold())
        ]
        today = dt_util.now().date().isoformat()
        upcoming = [i for i in matches if i.date >= today]
        if upcoming:
            return upcoming[0]
        if matches:
            return matches[-1]
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="unknown_meal_item", translation_placeholders={"item": ref}
        )

    # HA-only order

    @callback
    def reorder(self, plan_id: str, on: str, meal: str, item_ids: list[str]) -> None:
        """Put these items first, in this order, within their day and meal. Others in the slot follow."""
        items = self.ordered_items(plan_id)
        slot = [i.id for i in items if i.date == on and i.meal.casefold() == meal.casefold()]
        unknown = [i for i in item_ids if i not in slot]
        if unknown:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="not_in_slot",
                translation_placeholders={"date": on, "meal": meal},
            )
        new_slot = list(dict.fromkeys(item_ids)) + [i for i in slot if i not in item_ids]
        # Keep everyone else where they are; the slot's items take the slot's old places.
        slots = iter(new_slot)
        order = [next(slots) if i.id in slot else i.id for i in items]
        self.set_order(plan_id, order)
