"""Config flow: sign in once, keep only the session token (docs/decisions/0001)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import logging
from typing import Any
from urllib.parse import urlsplit

from homeassistant.config_entries import ConfigEntryState, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, CONF_TOKEN, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .api import (
    HOSTED_API_HOST,
    AuthFailed,
    CannotConnect,
    LoginResult,
    NoPassword,
    NotRecipeSage,
    RateLimited,
    RecipeSageClient,
    RecipeSageError,
    discover_api_base,
)
from .const import CONF_FRIEND_LISTS, CONF_LABEL_LISTS, CONF_USER_ID, DOMAIN
from .coordinator import RecipeSageConfigEntry

_LOGGER = logging.getLogger(__name__)

HOSTED_URL = f"https://{HOSTED_API_HOST}"

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password"))

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        vol.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
        vol.Required(CONF_VERIFY_SSL, default=True): bool,
    }
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR})


def _unique_id(api_base: str, user_id: str) -> str:
    return f"{urlsplit(api_base).netloc}:{user_id}"


def _error_key(err: RecipeSageError) -> str:
    if isinstance(err, AuthFailed):
        return "invalid_auth"
    if isinstance(err, NoPassword):
        return "no_password"
    if isinstance(err, RateLimited):
        return "rate_limited"
    if isinstance(err, NotRecipeSage):
        return "not_recipesage"
    if isinstance(err, CannotConnect):
        return "cannot_connect"
    return "unknown"


class RecipeSageConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a RecipeSage account."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: RecipeSageConfigEntry) -> RecipeSageOptionsFlow:
        return RecipeSageOptionsFlow()

    async def _login(
        self, url: str, email: str, password: str, verify_ssl: bool
    ) -> tuple[RecipeSageClient, LoginResult]:
        session = async_get_clientsession(self.hass, verify_ssl=verify_ssl)
        api_base, _paths = await discover_api_base(session, url)
        client = RecipeSageClient(session, api_base)
        return client, await client.login(email, password)

    @staticmethod
    async def _display_name(client: RecipeSageClient) -> str | None:
        """The profile name for the entry title; not worth failing setup over."""
        try:
            return await client.get_display_name()
        except RecipeSageError as err:
            _LOGGER.debug("Could not read the profile name: %s", err)
            return None

    @staticmethod
    async def _abort_and_sign_out_if(client: RecipeSageClient, check: Callable[[], None], reason: str) -> None:
        """Run an abort check; if the flow aborts, end the session we just opened so it isn't left behind."""
        try:
            check()
        except AbortFlow:
            try:
                await client.logout()
            except RecipeSageError as err:
                _LOGGER.debug("Could not end the unused session (%s): %s", reason, err)
            raise

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                client, login = await self._login(
                    user_input[CONF_URL], user_input[CONF_EMAIL], user_input[CONF_PASSWORD], user_input[CONF_VERIFY_SSL]
                )
            except RecipeSageError as err:
                errors["base"] = _error_key(err)
                _LOGGER.debug("Sign-in failed: %s", err)
            else:
                await self.async_set_unique_id(_unique_id(client.api_base, login.user_id))
                await self._abort_and_sign_out_if(
                    client, lambda: self._abort_if_unique_id_configured(), "already_configured"
                )
                return self.async_create_entry(
                    title=await self._display_name(client) or "RecipeSage",
                    data={
                        CONF_URL: client.api_base,
                        CONF_VERIFY_SSL: user_input[CONF_VERIFY_SSL],
                        CONF_EMAIL: login.email,
                        CONF_USER_ID: login.user_id,
                        CONF_TOKEN: login.token,
                    },
                )
            # Never send the password back to the form.
            user_input = {k: v for k, v in user_input.items() if k != CONF_PASSWORD}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
            description_placeholders={"example_url": "https://recipes.example.com", "hosted_url": HOSTED_URL},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                client, login = await self._login(
                    entry.data[CONF_URL], entry.data[CONF_EMAIL], user_input[CONF_PASSWORD], entry.data[CONF_VERIFY_SSL]
                )
            except RecipeSageError as err:
                errors["base"] = _error_key(err)
                _LOGGER.debug("Re-authentication failed: %s", err)
            else:
                await self.async_set_unique_id(_unique_id(client.api_base, login.user_id))
                await self._abort_and_sign_out_if(
                    client, lambda: self._abort_if_unique_id_mismatch(reason="wrong_account"), "wrong_account"
                )
                return self.async_update_reload_and_abort(entry, data_updates={CONF_TOKEN: login.token})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            errors=errors,
            description_placeholders={"account": entry.title},
        )


class RecipeSageOptionsFlow(OptionsFlow):
    """Choose which labels and friends get their own recipe pick list."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry: RecipeSageConfigEntry = self.config_entry
        if entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        if user_input is not None:
            return self.async_create_entry(data={**entry.options, **user_input})
        book = entry.runtime_data.recipes.data
        label_options = [SelectOptionDict(value=label, label=label) for label in book.labels]
        friend_options = [SelectOptionDict(value=friend.id, label=friend.name) for friend in book.friends]
        schema = vol.Schema(
            {
                vol.Optional(CONF_LABEL_LISTS, default=[]): SelectSelector(
                    SelectSelectorConfig(options=label_options, multiple=True)
                ),
                vol.Optional(CONF_FRIEND_LISTS, default=[]): SelectSelector(
                    SelectSelectorConfig(options=friend_options, multiple=True)
                ),
            }
        )
        # Drop saved choices for labels or friends that no longer exist.
        current = {
            CONF_LABEL_LISTS: [v for v in entry.options.get(CONF_LABEL_LISTS, []) if v in book.labels],
            CONF_FRIEND_LISTS: [v for v in entry.options.get(CONF_FRIEND_LISTS, []) if book.friend(v)],
        }
        return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(schema, current))
