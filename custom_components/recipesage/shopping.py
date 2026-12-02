"""Shopping lists: a coordinator mirroring every list the account can see (phase 4).

Polling, realtime refreshes and external-change events come from
`lists.ItemListCoordinator`.
"""

from __future__ import annotations

from homeassistant.core import callback

from .const import EVENT_SHOPPING_LIST_CHANGED, KIND_SHOPPING_LIST, SIGNAL_SHOPPING_LIST_UPDATED
from .lists import ItemListCoordinator
from .models import ShoppingList, ShoppingListItem


def display_category(category: str | None) -> str | None:
    """RecipeSage marks automatically chosen categories with a `::` prefix."""
    if not category:
        return None
    return category.removeprefix("::") or None


class ShoppingListCoordinator(ItemListCoordinator[ShoppingList, ShoppingListItem]):
    """Every shopping list of one account, with items."""

    kind = KIND_SHOPPING_LIST
    event = EVENT_SHOPPING_LIST_CHANGED
    signal = SIGNAL_SHOPPING_LIST_UPDATED
    order_key = "shopping_order"

    async def _fetch_containers(self) -> list[ShoppingList]:
        return await self.client.get_shopping_lists()

    async def _fetch_items(self, container_id: str) -> list[ShoppingListItem]:
        return await self.client.get_shopping_list_items(container_id)

    def ordered_items(self, list_id: str) -> list[ShoppingListItem]:
        """Items in the HA-only manual order; items never moved follow, by category then title."""
        items = list(self.data.items.get(list_id, [])) if self.data else []
        position = self.positions(list_id)
        return sorted(
            items,
            key=lambda i: (
                position.get(i.id, len(position)),
                (display_category(i.category) or "￿").casefold(),
                i.title.casefold(),
            ),
        )

    @callback
    def move(self, list_id: str, uid: str, previous_uid: str | None) -> None:
        order = [item.id for item in self.ordered_items(list_id) if item.id != uid]
        order.insert(order.index(previous_uid) + 1 if previous_uid in order else 0, uid)
        self.set_order(list_id, order)
