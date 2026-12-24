"""Serves Basil's dashboard cards and loads them on every dashboard, so there's no resource to add."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import CARDS_PATH, CARDS_URL, DOMAIN

# the cards and the fonts they load for Basil's look
WWW = Path(__file__).parent / "www"


async def async_register_cards(hass: HomeAssistant, version: str) -> None:
    """Once per Home Assistant start, however many Basil servers are set up."""
    key = f"{DOMAIN}_cards"
    if hass.data.get(key):
        return
    hass.data[key] = True
    await hass.http.async_register_static_paths([StaticPathConfig(CARDS_PATH, str(WWW), False)])
    # the version makes browsers fetch the new cards after an update
    add_extra_js_url(hass, f"{CARDS_URL}?v={version}")
