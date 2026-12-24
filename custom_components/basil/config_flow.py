"""Set-up: Basil Server's address and a service account's API key."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import BasilApi, BasilAuthError, BasilConnectionError, BasilError
from .const import (
    CONF_CHORE_DONE_BY,
    CONF_DUE_SOON_DAYS,
    CONF_MEAL_DAYS,
    CONF_SCAN_INTERVAL,
    CONF_VERIFY_SSL,
    DEFAULT_CHORE_DONE_BY,
    DEFAULT_DUE_SOON_DAYS,
    DEFAULT_MEAL_DAYS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    DONE_BY_ACCOUNT,
    DONE_BY_ASSIGNED,
    MODULES,
    NAME,
)


async def _check(hass, url: str, key: str, verify_ssl: bool = True) -> tuple[dict, dict | None]:
    api = BasilApi(async_get_clientsession(hass, verify_ssl=verify_ssl), url, key)
    info = await api.system_info()
    await api.check_key()
    return info, await api.modules()


def _normalize(url: str) -> str:
    url = url.strip().rstrip("/")
    if url.endswith("/api"):
        url = url[:-4]
    if "://" not in url:
        url = f"http://{url}"
    return url


class BasilConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _validate(self, url: str, key: str, verify_ssl: bool = True) -> tuple[dict[str, str], dict | None]:
        errors: dict[str, str] = {}
        info = None
        try:
            info, modules = await _check(self.hass, url, key, verify_ssl)
            if modules is not None and all(modules.get(m, "none") == "none" for m in MODULES):
                errors["base"] = "no_modules"
        except BasilAuthError:
            errors["base"] = "invalid_auth"
        except BasilConnectionError:
            errors["base"] = "cannot_connect"
        except BasilError:
            errors["base"] = "not_basil"
        return errors, info

    @staticmethod
    def _server_schema(with_key: bool = True) -> vol.Schema:
        fields: dict = {vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL))}
        if with_key:
            fields[vol.Required(CONF_API_KEY)] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        fields[vol.Optional(CONF_VERIFY_SSL, default=True)] = BooleanSelector()
        return vol.Schema(fields)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = _normalize(user_input[CONF_URL])
            key = user_input[CONF_API_KEY].strip()
            verify = user_input.get(CONF_VERIFY_SSL, True)
            self._async_abort_entries_match({CONF_URL: url})
            errors, info = await self._validate(url, key, verify)
            if not errors:
                server = (info or {}).get("server") or {}
                title = NAME if server.get("name") == "basil-server" else f"{NAME} (grocy)"
                return self.async_create_entry(
                    title=title, data={CONF_URL: url, CONF_API_KEY: key, CONF_VERIFY_SSL: verify}
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(self._server_schema(), user_input),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new address or key, or the certificate check turned off or on."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            url = _normalize(user_input[CONF_URL])
            key = user_input[CONF_API_KEY].strip()
            verify = user_input.get(CONF_VERIFY_SSL, True)
            if url != entry.data[CONF_URL]:
                self._async_abort_entries_match({CONF_URL: url})
            errors, _ = await self._validate(url, key, verify)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_URL: url, CONF_API_KEY: key, CONF_VERIFY_SSL: verify}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(self._server_schema(), user_input or dict(entry.data)),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            errors, _ = await self._validate(entry.data[CONF_URL], key, entry.data.get(CONF_VERIFY_SSL, True))
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_API_KEY: key})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {vol.Required(CONF_API_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
            ),
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return BasilOptionsFlow()


def _days(low: int, high: int) -> NumberSelector:
    return NumberSelector(NumberSelectorConfig(min=low, max=high, step=1, mode=NumberSelectorMode.BOX))


class BasilOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                data={k: v if k == CONF_CHORE_DONE_BY else int(v) for k, v in user_input.items()}
            )
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DUE_SOON_DAYS, default=options.get(CONF_DUE_SOON_DAYS, DEFAULT_DUE_SOON_DAYS)
                    ): _days(1, 60),
                    vol.Required(CONF_MEAL_DAYS, default=options.get(CONF_MEAL_DAYS, DEFAULT_MEAL_DAYS)): _days(1, 14),
                    vol.Required(
                        CONF_SCAN_INTERVAL, default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
                    ): _days(15, 3600),
                    vol.Required(
                        CONF_CHORE_DONE_BY, default=options.get(CONF_CHORE_DONE_BY, DEFAULT_CHORE_DONE_BY)
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[DONE_BY_ASSIGNED, DONE_BY_ACCOUNT],
                            translation_key=CONF_CHORE_DONE_BY,
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
        )
