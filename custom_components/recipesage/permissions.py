"""Who may change shopping lists and meal plans (docs/decisions/0004).

RecipeSage's API has no per-user scopes, so this is enforced in the
integration, in `WriteGateway`, for every write.
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .const import (
    CONF_ALLOW_AUTOMATIONS,
    CONF_MEAL_PLAN_WRITERS,
    CONF_SHOPPING_LIST_WRITERS,
    DOMAIN,
    KIND_MEAL_PLAN,
    KIND_SHOPPING_LIST,
)
from .coordinator import RecipeSageConfigEntry

WRITERS_OPTION = {KIND_SHOPPING_LIST: CONF_SHOPPING_LIST_WRITERS, KIND_MEAL_PLAN: CONF_MEAL_PLAN_WRITERS}


class NotAllowed(ServiceValidationError):
    """The HA user (or automation) may not make this change."""

    def __init__(self, kind: str) -> None:
        super().__init__(
            translation_domain=DOMAIN,
            translation_key="not_allowed_shopping_list" if kind == KIND_SHOPPING_LIST else "not_allowed_meal_plan",
        )


async def async_is_allowed(hass: HomeAssistant, entry: RecipeSageConfigEntry, user_id: str | None, kind: str) -> bool:
    """Whether `user_id` may change items of this kind. `None` means an automation or script."""
    if user_id is None:
        return bool(entry.options.get(CONF_ALLOW_AUTOMATIONS, True))
    user = await hass.auth.async_get_user(user_id)
    if user is None or not user.is_active:
        return False
    writers = entry.options.get(WRITERS_OPTION[kind])
    if writers is None:
        return user.is_admin
    return user_id in writers
