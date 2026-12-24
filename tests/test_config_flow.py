"""The set-up form, the new-key form and the options."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.basil.api import BasilAuthError, BasilConnectionError
from custom_components.basil.const import DOMAIN

from .conftest import URL


async def start(hass: HomeAssistant):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})


async def test_set_up(hass: HomeAssistant, fake_api) -> None:
    result = await start(hass)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "basil.test:9283/api/", CONF_API_KEY: " secret "}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Basil"
    assert result["data"] == {CONF_URL: URL, CONF_API_KEY: "secret", "verify_ssl": True}


async def test_errors(hass: HomeAssistant, fake_api) -> None:
    for fail, error in ((BasilAuthError("no", 401), "invalid_auth"), (BasilConnectionError("down"), "cannot_connect")):
        fake_api.fail = fail
        result = await start(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_URL: URL, CONF_API_KEY: "secret"}
        )
        assert result["errors"] == {"base": error}


async def test_nothing_to_show(hass: HomeAssistant, fake_api) -> None:
    fake_api.modules_ = {k: "none" for k in fake_api.modules_}
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_KEY: "x"})
    assert result["errors"] == {"base": "no_modules"}


async def test_once_per_server(hass: HomeAssistant, fake_api, entry) -> None:
    entry.add_to_hass(hass)
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: URL, CONF_API_KEY: "x"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth(hass: HomeAssistant, fake_api, entry) -> None:
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "new-key"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_API_KEY] == "new-key"
    await hass.async_block_till_done()  # the reload with the new key


async def test_options(hass: HomeAssistant, fake_api, entry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"due_soon_days": 3, "meal_days": 2, "scan_interval": 120, "chore_done_by": "account"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {"due_soon_days": 3, "meal_days": 2, "scan_interval": 120, "chore_done_by": "account"}
    assert len(hass.states.get("sensor.basil_meals_today").attributes["days"]) == 2


async def test_reconfigure(hass: HomeAssistant, fake_api, entry) -> None:
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: "https://basil.test/", CONF_API_KEY: "new", "verify_ssl": False}
    )
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert dict(entry.data) == {CONF_URL: "https://basil.test", CONF_API_KEY: "new", "verify_ssl": False}
