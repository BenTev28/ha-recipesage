"""Services: recipe lookups (read-only), undo and the change history, and changes to shopping lists and meal plans."""

from __future__ import annotations

from typing import Any

from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_CONFIG_ENTRY_ID, ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er, service as service_helper
import voluptuous as vol

from .api import RecipeSageError
from .const import DOMAIN, KIND_MEAL_PLAN, KIND_SHOPPING_LIST
from .coordinator import RecipeSageConfigEntry
from .models import RecipeSummary

ATTR_RECIPE_ID = "recipe_id"
ATTR_QUERY = "query"
ATTR_LABEL = "label"
ATTR_FRIEND = "friend"
ATTR_JOURNAL_ID = "journal_id"
ATTR_LIMIT = "limit"
ATTR_KIND = "kind"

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


UNDO_SCHEMA = vol.Schema({vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string, vol.Optional(ATTR_JOURNAL_ID): cv.string})
AUDIT_LOG_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(ATTR_LIMIT, default=50): vol.All(vol.Coerce(int), vol.Range(min=1, max=1000)),
        vol.Optional(ATTR_KIND): vol.In([KIND_SHOPPING_LIST, KIND_MEAL_PLAN]),
    }
)


SHOPPING_ITEM = vol.Any(cv.string, vol.Schema({vol.Required("title"): cv.string, vol.Optional("category"): cv.string}))
SHOPPING_ENTITY_SERVICES: list[tuple[str, str, dict[Any, Any]]] = [
    ("add_shopping_items", "async_add_items", {vol.Required("items"): vol.All(cv.ensure_list, [SHOPPING_ITEM])}),
    (
        "update_shopping_item",
        "async_service_update_item",
        {
            vol.Required("item"): cv.string,
            vol.Optional("title"): vol.All(cv.string, vol.Length(min=1, max=254)),
            vol.Optional("completed"): cv.boolean,
            vol.Optional("category"): vol.All(cv.string, vol.Length(min=1)),
        },
    ),
    (
        "check_shopping_items",
        "async_service_check_items",
        {
            vol.Required("items"): vol.All(cv.ensure_list, [cv.string]),
            vol.Optional("checked", default=True): cv.boolean,
        },
    ),
    (
        "delete_shopping_items",
        "async_service_delete_items",
        {
            vol.Optional("items"): vol.All(cv.ensure_list, [cv.string]),
            vol.Optional("checked", default=False): cv.boolean,
        },
    ),
]


MEAL = vol.All(cv.string, vol.Length(min=1, max=254))
TITLE = vol.All(cv.string, vol.Length(min=1, max=254))
NOTES = vol.All(cv.string, vol.Length(max=10000))
MEAL_PLAN_ENTITY_SERVICES: list[tuple[str, str, dict[Any, Any]]] = [
    (
        "add_meal_plan_item",
        "async_service_add_item",
        {
            vol.Required("date"): cv.date,
            vol.Required("meal"): MEAL,
            vol.Optional("recipe"): cv.string,
            vol.Optional("title"): TITLE,
            vol.Optional("notes"): NOTES,
        },
    ),
    (
        "update_meal_plan_item",
        "async_service_update_item",
        {
            vol.Required("item"): cv.string,
            vol.Optional("item_date"): cv.date,
            vol.Optional("date"): cv.date,
            vol.Optional("meal"): MEAL,
            vol.Optional("title"): TITLE,
            vol.Optional("notes"): NOTES,
        },
    ),
    (
        "delete_meal_plan_items",
        "async_service_delete_items",
        {vol.Required("items"): vol.All(cv.ensure_list, [cv.string]), vol.Optional("date"): cv.date},
    ),
    (
        "reorder_meal_plan_items",
        "async_service_reorder_items",
        {
            vol.Required("date"): cv.date,
            vol.Required("meal"): MEAL,
            vol.Required("items"): vol.All(cv.ensure_list, [cv.string], vol.Length(min=1)),
        },
    ),
]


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


async def present_journal(hass: HomeAssistant, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Journal entries for people: adds each HA user's name."""
    names = {user.id: user.name for user in await hass.auth.async_get_users()}
    return [{**e, "user_name": names.get(e.get("user_id")) if e.get("user_id") else None} for e in entries]


async def _undo(call: ServiceCall) -> ServiceResponse:
    entry = loaded_entry(call.hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
    journal = await entry.runtime_data.gateway.async_undo(call.data.get(ATTR_JOURNAL_ID), call.context)
    return (await present_journal(call.hass, [journal]))[0]


async def _get_audit_log(call: ServiceCall) -> ServiceResponse:
    entry = loaded_entry(call.hass, call.data.get(ATTR_CONFIG_ENTRY_ID))
    entries = entry.runtime_data.journal.entries(call.data[ATTR_LIMIT], call.data.get(ATTR_KIND))
    return {"entries": await present_journal(call.hass, entries)}


@callback
def async_register_services(hass: HomeAssistant) -> None:
    hass.services.async_register(
        DOMAIN, "get_recipe", _get_recipe, schema=GET_RECIPE_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "search_recipes", _search_recipes, schema=SEARCH_RECIPES_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(DOMAIN, "undo", _undo, schema=UNDO_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(
        DOMAIN, "get_audit_log", _get_audit_log, schema=AUDIT_LOG_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    for name, func, schema in SHOPPING_ENTITY_SERVICES:
        # Targets the integration's to-do entities; each runs through the write gateway as the caller.
        service_helper.async_register_platform_entity_service(
            hass,
            DOMAIN,
            name,
            entity_domain=TODO_DOMAIN,
            schema=schema,
            func=func,
            supports_response=SupportsResponse.OPTIONAL,
        )
    for name, func, schema in MEAL_PLAN_ENTITY_SERVICES:
        # Targets the integration's calendar entities; each runs through the write gateway as the caller.
        service_helper.async_register_platform_entity_service(
            hass,
            DOMAIN,
            name,
            entity_domain=CALENDAR_DOMAIN,
            schema=schema,
            func=func,
            supports_response=SupportsResponse.NONE if name == "reorder_meal_plan_items" else SupportsResponse.OPTIONAL,
        )
