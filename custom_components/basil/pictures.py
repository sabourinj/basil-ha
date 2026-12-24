"""Product and recipe pictures for the dashboard, fetched from Basil with the key Home Assistant holds.

A dashboard <img> can't send a key, so the address itself carries a signature: an HMAC of the entry,
picture group and file name, under a secret made fresh each time Home Assistant starts. Only addresses
the entities handed out work, and only for product and recipe pictures.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .api import BasilError
from .const import DOMAIN, PICTURE_GROUPS, PICTURES_URL

_SECRET = f"{DOMAIN}_picture_secret"
DEFAULT_WIDTH = 400
MAX_WIDTH = 2000


def _secret(hass: HomeAssistant) -> bytes:
    if _SECRET not in hass.data:
        hass.data[_SECRET] = secrets.token_bytes(32)
    return hass.data[_SECRET]


def _sign(hass: HomeAssistant, entry_id: str, group: str, name_b64: str) -> str:
    message = f"{entry_id}/{group}/{name_b64}".encode()
    return hmac.new(_secret(hass), message, hashlib.sha256).hexdigest()[:32]


def picture_url(hass: HomeAssistant, entry_id: str, group: str, file_name: str | None) -> str | None:
    """The dashboard address of a picture, or None when there isn't one."""
    if not file_name or group not in PICTURE_GROUPS:
        return None
    name_b64 = base64.urlsafe_b64encode(file_name.encode()).decode().rstrip("=")
    return f"{PICTURES_URL}/{entry_id}/{group}/{name_b64}?t={_sign(hass, entry_id, group, name_b64)}"


def register(hass: HomeAssistant) -> None:
    if not hass.data.get(f"{DOMAIN}_pictures_view"):
        hass.http.register_view(BasilPictureView())
        hass.data[f"{DOMAIN}_pictures_view"] = True


class BasilPictureView(HomeAssistantView):
    url = PICTURES_URL + "/{entry_id}/{group}/{name_b64}"
    name = "api:basil:pictures"
    requires_auth = False  # the signature stands in for it: see above

    async def get(self, request: web.Request, entry_id: str, group: str, name_b64: str) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        if group not in PICTURE_GROUPS or not hmac.compare_digest(
            request.query.get("t", ""), _sign(hass, entry_id, group, name_b64)
        ):
            return web.Response(status=404)
        entry = hass.config_entries.async_get_entry(entry_id)
        coordinator = getattr(entry, "runtime_data", None) if entry and entry.domain == DOMAIN else None
        if coordinator is None:
            return web.Response(status=404)
        try:
            width = min(MAX_WIDTH, max(16, int(request.query.get("width", DEFAULT_WIDTH))))
        except ValueError:
            width = DEFAULT_WIDTH
        try:
            name = base64.urlsafe_b64decode(name_b64 + "=" * (-len(name_b64) % 4)).decode()
        except (ValueError, UnicodeDecodeError):
            return web.Response(status=404)
        # grocy's file names are standard base64 in the path
        grocy_name = base64.b64encode(name.encode()).decode()
        try:
            body, content_type = await coordinator.api.picture(group, grocy_name, width)
        except BasilError as err:
            return web.Response(status=404 if err.status in (400, 404) else 502)
        return web.Response(body=body, content_type=content_type.split(";")[0],
                            headers={"Cache-Control": "private, max-age=86400"})
