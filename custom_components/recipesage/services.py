"""Services. Phase 2 adds read-only recipe lookups that return data to the caller."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_CONFIG_ENTRY_ID, ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
import voluptuous as vol

from .api import RecipeSageError
from .const import DOMAIN
from .coordinator import RecipeSageConfigEntry
from .models import RecipeSummary

ATTR_RECIPE_ID = "recipe_id"
ATTR_QUERY = "query"
ATTR_LABEL = "label"
ATTR_FRIEND = "friend"

GET_RECIPE_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
            vol.Exclusive(ATTR_RECIPE_ID, "recipe"): cv.string,
            vol.Exclusive(ATTR_ENTITY_ID, "recipe"): cv.entity_id,
        }
    ),
    cv.has_at_least_one_key(ATTR_RECIPE_ID, ATTR_ENTITY_ID),
)
SEARCH_RECIPES_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Required(ATTR_QUERY): vol.All(cv.string, vol.Length(min=1, max=255)),
        vol.Optional(ATTR_LABEL): cv.string,
        vol.Optional(ATTR_FRIEND): cv.string,
    }
)


def loaded_entry(hass: HomeAssistant, entry_id: str | None) -> RecipeSageConfigEntry:
    """The loaded RecipeSage entry with this ID, or the only one if no ID is given."""
    if entry_id is None:
        entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
        if len(entries) != 1:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="choose_account")
        return entries[0]
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_account")
    if entry.state is not ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="account_not_loaded")
    return entry


def resolve_friend(entry: RecipeSageConfigEntry, friend: str) -> str:
    """Accept a friend's ID or name (case-insensitive) and return the ID."""
    friends = entry.runtime_data.recipes.data.friends
    for candidate in friends:
        if friend == candidate.id or friend.casefold() == candidate.name.casefold():
            return candidate.id
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="unknown_friend", translation_placeholders={"friend": friend}
    )


async def _get_recipe(call: ServiceCall) -> ServiceResponse:
    hass = call.hass
    entry_id = call.data.get(ATTR_CONFIG_ENTRY_ID)
    recipe_id = call.data.get(ATTR_RECIPE_ID)
    if entity_id := call.data.get(ATTR_ENTITY_ID):
        registry_entry = er.async_get(hass).async_get(entity_id)
        state = hass.states.get(entity_id)
        if registry_entry is None or registry_entry.platform != DOMAIN or state is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_a_pick_list")
        entry_id = registry_entry.config_entry_id
        recipe_id = state.attributes.get(ATTR_RECIPE_ID)
        if not recipe_id:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="nothing_selected")
    entry = loaded_entry(hass, entry_id)
    try:
        recipe = await entry.runtime_data.client.get_recipe(recipe_id)
    except RecipeSageError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="request_failed", translation_placeholders={"error": str(err)}
        ) from err
    return recipe.as_dict()


async def _search_recipes(call: ServiceCall) -> ServiceResponse:
    entry = loaded_entry(call.hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
    user_ids = [resolve_friend(entry, call.data[ATTR_FRIEND])] if ATTR_FRIEND in call.data else None
    labels = [call.data[ATTR_LABEL]] if ATTR_LABEL in call.data else None
    try:
        results: list[RecipeSummary] = await entry.runtime_data.client.search_recipes(
            call.data[ATTR_QUERY], user_ids=user_ids, labels=labels
        )
    except RecipeSageError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="request_failed", translation_placeholders={"error": str(err)}
        ) from err
    recipes: list[Any] = [recipe.as_dict() for recipe in results]
    return {"recipes": recipes}


@callback
def async_register_services(hass: HomeAssistant) -> None:
    hass.services.async_register(
        DOMAIN, "get_recipe", _get_recipe, schema=GET_RECIPE_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "search_recipes", _search_recipes, schema=SEARCH_RECIPES_SCHEMA, supports_response=SupportsResponse.ONLY
    )
