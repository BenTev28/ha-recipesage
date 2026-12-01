"""Logbook descriptions for RecipeSage change events."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.logbook import LOGBOOK_ENTRY_MESSAGE, LOGBOOK_ENTRY_NAME
from homeassistant.core import Event, HomeAssistant, callback

from .const import DOMAIN, EVENT_MEAL_PLAN_CHANGED, EVENT_SHOPPING_LIST_CHANGED

MAX_TITLES = 3


def _titles(items: list[dict[str, Any]]) -> str:
    titles = [str(item.get("title", "")) for item in items]
    shown = ", ".join(titles[:MAX_TITLES])
    return f"{shown} and {len(titles) - MAX_TITLES} more" if len(titles) > MAX_TITLES else shown


def describe_change(data: dict[str, Any]) -> str:
    """One line: what changed, and where the change came from."""
    what = "shopping list" if data.get("kind") == "shopping_list" else "meal plan"
    parts = []
    if data.get("added"):
        parts.append(f"added {_titles(data['added'])}")
    if data.get("changed"):
        parts.append(f"changed {_titles([c['after'] for c in data['changed']])}")
    if data.get("removed"):
        parts.append(f"removed {_titles(data['removed'])}")
    message = f"{what}: {'; '.join(parts) or 'updated'}"
    if data.get("action") == "undo":
        message += " (undo)"
    if data.get("origin") == "external":
        message += " (outside Home Assistant)"
    return message


@callback
def async_describe_events(
    hass: HomeAssistant, async_describe_event: Callable[[str, str, Callable[[Event], dict[str, str]]], None]
) -> None:
    @callback
    def describe(event: Event) -> dict[str, str]:
        return {LOGBOOK_ENTRY_NAME: "RecipeSage", LOGBOOK_ENTRY_MESSAGE: describe_change(event.data)}

    async_describe_event(DOMAIN, EVENT_SHOPPING_LIST_CHANGED, describe)
    async_describe_event(DOMAIN, EVENT_MEAL_PLAN_CHANGED, describe)
