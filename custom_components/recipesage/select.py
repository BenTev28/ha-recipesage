"""Recipe pick lists (select entities).

Choosing an option only changes the entity in Home Assistant; nothing is
written to RecipeSage. The chosen recipe's ID is in the `recipe_id`
attribute, and `recipesage.get_recipe` accepts the entity directly.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import slugify

from .const import CONF_FRIEND_LISTS, CONF_LABEL_LISTS, MAX_PICK_LIST_OPTIONS
from .coordinator import RecipeBookCoordinator, RecipeSageConfigEntry
from .entity import RecipeSageEntity
from .models import RecipeSummary

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0

ATTR_RECIPE_ID = "recipe_id"


def unique_titles(recipes: list[RecipeSummary]) -> dict[str, str]:
    """Map option text to recipe ID. Repeated titles get " (2)", " (3)" and so on."""
    options: dict[str, str] = {}
    seen: dict[str, int] = {}
    for recipe in recipes[:MAX_PICK_LIST_OPTIONS]:
        count = seen.get(recipe.title, 0) + 1
        seen[recipe.title] = count
        options[recipe.title if count == 1 else f"{recipe.title} ({count})"] = recipe.id
    return options


async def async_setup_entry(
    hass: HomeAssistant, entry: RecipeSageConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data.recipes
    book = coordinator.data
    entities: list[RecipePickList] = [RecipePickList(coordinator, "all", None)]
    entities += [
        RecipePickList(coordinator, "label", label)
        for label in entry.options.get(CONF_LABEL_LISTS, [])
        if label in book.labels
    ]
    entities += [
        RecipePickList(coordinator, "friend", friend_id)
        for friend_id in entry.options.get(CONF_FRIEND_LISTS, [])
        if book.friend(friend_id)
    ]
    async_add_entities(entities)


class RecipePickList(RecipeSageEntity, SelectEntity, RestoreEntity):
    """A pick list of recipe titles: all of the account's, one label's, or one friend's."""

    def __init__(self, coordinator: RecipeBookCoordinator, kind: str, key: str | None) -> None:
        super().__init__(coordinator)
        self._kind = kind
        self._key = key
        entry_id = coordinator.config_entry.entry_id
        if kind == "all":
            self._attr_translation_key = "recipes"
            self._attr_unique_id = f"{entry_id}_recipes"
        elif kind == "label":
            self._attr_translation_key = "label_recipes"
            self._attr_translation_placeholders = {"label": key or ""}
            self._attr_unique_id = f"{entry_id}_label_{slugify(key or '')}"
        else:
            friend = coordinator.data.friend(key or "")
            self._attr_translation_key = "friend_recipes"
            self._attr_translation_placeholders = {"friend": friend.name if friend else ""}
            self._attr_unique_id = f"{entry_id}_friend_{key}"
        self._option_ids: dict[str, str] = {}
        self._current: str | None = None
        self._restored_id: str | None = None
        self._warned_truncated = False
        self._refresh_options()

    def _recipes(self) -> list[RecipeSummary]:
        book = self.coordinator.data
        if self._kind == "label":
            return book.recipes_with_label(self._key or "")
        if self._kind == "friend":
            return book.friend_recipes.get(self._key or "", [])
        return book.recipes

    def _refresh_options(self) -> None:
        recipes = self._recipes()
        if len(recipes) > MAX_PICK_LIST_OPTIONS and not self._warned_truncated:
            _LOGGER.warning(
                "A recipe pick list has %s recipes; only the first %s (by title) are offered",
                len(recipes),
                MAX_PICK_LIST_OPTIONS,
            )
            self._warned_truncated = True
        self._option_ids = unique_titles(recipes)
        self._attr_options = list(self._option_ids)
        # Keep the selection if the recipe still exists, following renames by ID.
        wanted = self._option_ids.get(self._current or "") or self._restored_id
        self._current = next((title for title, rid in self._option_ids.items() if rid == wanted), None)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._restored_id = last.attributes.get(ATTR_RECIPE_ID)
            self._refresh_options()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._refresh_options()
        super()._handle_coordinator_update()

    @property
    def current_option(self) -> str | None:
        return self._current

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {ATTR_RECIPE_ID: self._option_ids.get(self._current or "")}

    async def async_select_option(self, option: str) -> None:
        self._current = option
        self._restored_id = self._option_ids.get(option)
        self.async_write_ha_state()
