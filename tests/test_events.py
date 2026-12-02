"""Phase 6: event entities that fire when a shopping list or meal plan changes."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.const import DOMAIN, SIGNAL_MEAL_PLAN_UPDATED, SIGNAL_SHOPPING_LIST_UPDATED

from .conftest import mock_server
from .test_safety import LIST_ID, PLAN_ID, FakeLists

SHOPPING = "event.test_cook_groceries_changes"
MEALS = "event.test_cook_dinners_changes"


@pytest.fixture
def fake(aioclient_mock: AiohttpClientMocker) -> FakeLists:
    fake = FakeLists()
    fake.add_shopping("Milk")
    fake.add_meal("Soup", dt_util.now().date().isoformat(), "dinner")
    mock_server(aioclient_mock, shopping=False)
    fake.install(aioclient_mock)
    return fake


@pytest.fixture
async def loaded(hass: HomeAssistant, fake: FakeLists, config_entry: MockConfigEntry) -> MockConfigEntry:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


async def test_entities_exist(hass: HomeAssistant, loaded) -> None:
    for entity_id in (SHOPPING, MEALS):
        state = hass.states.get(entity_id)
        assert state is not None, entity_id
        assert state.state == "unknown"  # nothing has happened yet
        assert state.attributes["event_types"] == ["changed_in_home_assistant", "changed_elsewhere"]


async def test_change_in_home_assistant(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    await hass.services.async_call(
        DOMAIN, "add_shopping_items", {"entity_id": "todo.test_cook_groceries", "items": ["Eggs"]}, blocking=True
    )
    await hass.async_block_till_done()
    state = hass.states.get(SHOPPING)
    assert state.attributes["event_type"] == "changed_in_home_assistant"
    assert state.attributes["action"] == "add"
    assert state.attributes["added"] == ["Eggs"]
    assert state.attributes["journal_id"]
    assert hass.states.get(MEALS).state == "unknown"  # only the list that changed


async def test_change_elsewhere(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    item = next(iter(fake.meals))
    fake.meals[item]["title"] = "Lentil soup"
    fake.stamp(fake.meals[item])
    async_dispatcher_send(hass, SIGNAL_MEAL_PLAN_UPDATED.format(loaded.entry_id), PLAN_ID, False)
    await hass.async_block_till_done()
    state = hass.states.get(MEALS)
    assert state.attributes["event_type"] == "changed_elsewhere"
    assert state.attributes["changed"] == ["Lentil soup"]
    assert hass.states.get(SHOPPING).state == "unknown"


async def test_other_accounts_events_are_ignored(hass: HomeAssistant, loaded, fake: FakeLists) -> None:
    hass.bus.async_fire(
        "recipesage_shopping_list_changed",
        {"config_entry_id": "another", "container_id": LIST_ID, "origin": "external", "added": [{"title": "X"}]},
    )
    await hass.async_block_till_done()
    assert hass.states.get(SHOPPING).state == "unknown"
    # A realtime message about our own (unchanged) list doesn't fire either.
    async_dispatcher_send(hass, SIGNAL_SHOPPING_LIST_UPDATED.format(loaded.entry_id), LIST_ID, False)
    await hass.async_block_till_done()
    assert hass.states.get(SHOPPING).state == "unknown"
