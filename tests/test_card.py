"""The card is registered as a dashboard resource (so browsers never run a stale copy)."""

from __future__ import annotations

from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.recipesage.card import CARD_RESOURCE_URL
from custom_components.recipesage.const import CARD_URL, DOMAIN, VERSION

from .conftest import EMAIL, TOKEN, USER_ID, mock_server


def _ours(hass: HomeAssistant) -> list[dict]:
    return [r for r in hass.data[LOVELACE_DATA].resources.async_items() if r["url"].startswith(CARD_URL)]


async def _setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_card_added_as_resource(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "lovelace", {})
    assert await async_setup_component(hass, DOMAIN, {})
    assert [(r["url"], r["type"]) for r in _ours(hass)] == [(f"{CARD_URL}?v={VERSION}", "module")]
    assert f"{CARD_URL}?v={VERSION}" == CARD_RESOURCE_URL


async def test_old_version_is_updated_and_duplicates_removed(hass: HomeAssistant) -> None:
    assert await async_setup_component(hass, "lovelace", {})
    resources = hass.data[LOVELACE_DATA].resources
    await resources.async_get_info()
    await resources.async_create_item({"res_type": "module", "url": f"{CARD_URL}?v=0.0.1"})
    await resources.async_create_item({"res_type": "module", "url": f"{CARD_URL}?v=0.0.2"})
    await resources.async_create_item({"res_type": "module", "url": "/local/someone-elses-card.js"})

    assert await async_setup_component(hass, DOMAIN, {})
    assert [r["url"] for r in _ours(hass)] == [CARD_RESOURCE_URL]
    # Resources that aren't ours are left alone.
    assert "/local/someone-elses-card.js" in [r["url"] for r in resources.async_items()]


async def test_resource_removed_with_last_account(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, config_entry: MockConfigEntry
) -> None:
    assert await async_setup_component(hass, "lovelace", {})
    mock_server(aioclient_mock)
    other_api = "https://other.example.com/api"
    mock_server(aioclient_mock, api=other_api)
    other = MockConfigEntry(
        domain=DOMAIN,
        title="Other",
        unique_id="other.example.com:x",
        data={"url": other_api, "verify_ssl": True, "email": EMAIL, "user_id": USER_ID, "token": TOKEN},
    )
    await _setup_entry(hass, config_entry)
    await _setup_entry(hass, other)

    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert len(_ours(hass)) == 1  # another account still uses the card

    await hass.config_entries.async_remove(other.entry_id)
    await hass.async_block_till_done()
    assert _ours(hass) == []


async def test_without_dashboards(hass: HomeAssistant, hass_client) -> None:
    """No Lovelace (or YAML resources): the card is still served, and setup doesn't fail."""
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client()
    assert (await client.get(CARD_URL)).status == 200
