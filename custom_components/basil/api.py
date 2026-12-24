"""A small client for the Basil Server API (grocy's REST API under /api, plus Basil's own /api/basil).

No Home Assistant imports here, so the tests can run it against a real server.
"""

from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import quote

import aiohttp

USER_AGENT = "HomeAssistant-Basil"
TIMEOUT = aiohttp.ClientTimeout(total=20)


class BasilError(Exception):
    """The server answered with an error."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class BasilConnectionError(BasilError):
    """The server couldn't be reached."""


class BasilAuthError(BasilError):
    """The API key was refused (401)."""


class BasilForbidden(BasilError):
    """The account may not read or change this (403): its module access is None, or View for a change."""


def query(*conditions: str) -> list[tuple[str, str]]:
    """grocy's filter syntax: ?query[]=day>=2026-12-24&query[]=..."""
    return [("query[]", c) for c in conditions]


class BasilApi:
    def __init__(self, session: aiohttp.ClientSession, url: str, api_key: str, version: str = "") -> None:
        self._session = session
        self.url = url.rstrip("/")
        if self.url.endswith("/api"):
            self.url = self.url[:-4]
        self._key = api_key
        self._agent = f"{USER_AGENT}/{version}" if version else USER_AGENT

    async def _call(self, method: str, path: str, params: Any = None, body: Any = None) -> Any:
        headers = {"GROCY-API-KEY": self._key, "Accept": "application/json", "User-Agent": self._agent}
        try:
            async with self._session.request(
                method, f"{self.url}/api{path}", params=params, json=body, headers=headers, timeout=TIMEOUT
            ) as res:
                if res.status == 204:
                    return None
                text = await res.text()
                data: Any = None
                if text and "json" in res.headers.get("Content-Type", ""):
                    try:
                        data = await res.json(content_type=None)
                    except ValueError:
                        data = None
                if res.status >= 400:
                    message = (data or {}).get("error_message") if isinstance(data, dict) else None
                    message = message or f"{method} {path}: HTTP {res.status}"
                    if res.status == 401:
                        raise BasilAuthError(message, res.status)
                    if res.status == 403:
                        raise BasilForbidden(message, res.status)
                    raise BasilError(message, res.status)
                return data
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise BasilConnectionError(f"Can't reach {self.url}: {err}") from err

    async def get(self, path: str, params: Any = None) -> Any:
        return await self._call("GET", path, params=params)

    # ---------------------------------------------------------------- about the server and the account

    async def system_info(self) -> dict:
        return await self.get("/system/info")

    async def modules(self) -> dict[str, str] | None:
        """The account's level for each module (none, view, edit, manage). None on a plain grocy server,
        which has no module access: there every module is open."""
        try:
            return await self.get("/basil/me/modules")
        except BasilError as err:
            if err.status in (404, 405) and not isinstance(err, (BasilAuthError, BasilForbidden)):
                return None
            raise

    async def check_key(self) -> None:
        """/system/info answers without a key on some servers; this one doesn't."""
        await self.get("/user")

    # ---------------------------------------------------------------- reads

    async def shopping_lists(self) -> list[dict]:
        return await self.get("/objects/shopping_lists")

    async def shopping_items(self) -> list[dict]:
        """Every list's items, with product, unit and product group names."""
        return await self.get("/objects/uihelper_shopping_list")

    async def volatile(self, due_soon_days: int) -> dict:
        return await self.get("/stock/volatile", params={"due_soon_days": str(due_soon_days)})

    async def locations(self) -> list[dict]:
        return await self.get("/objects/locations")

    async def quantity_units(self) -> list[dict]:
        return await self.get("/objects/quantity_units")

    async def meal_plan(self, first: str, last: str) -> list[dict]:
        return await self.get("/objects/meal_plan", params=query(f"day>={first}", f"day<={last}"))

    async def meal_plan_sections(self) -> list[dict]:
        return await self.get("/objects/meal_plan_sections")

    async def recipes(self) -> list[dict]:
        return await self.get("/objects/recipes", params=query("type=normal"))

    async def product(self, product_id: int) -> dict:
        return await self.get(f"/objects/products/{product_id}")

    async def chores(self) -> list[dict]:
        return await self.get("/chores")

    async def chores_done_since(self, day: str) -> list[dict]:
        """Chores done (not skipped or undone) since that day, from the chore log."""
        return await self.get("/objects/chores_log", params=query("skipped=0", "undone=0", f"tracked_time>={day}"))

    async def chore_definitions(self) -> list[dict]:
        """The chores themselves, for what /chores leaves out, like the description."""
        return await self.get("/objects/chores")

    async def stock_current(self) -> list[dict]:
        """Every product in stock, with its amount, next due date and product."""
        return await self.get("/stock")

    async def recipes_fulfillment(self) -> list[dict]:
        return await self.get("/recipes/fulfillment")

    async def product_by_barcode(self, barcode: str) -> dict:
        return await self.get(f"/stock/products/by-barcode/{quote(barcode, safe='')}")

    async def product_details(self, product_id: int) -> dict:
        """The product with its stock amounts, as a barcode lookup gives them."""
        return await self.get(f"/stock/products/{product_id}")

    async def product_userfields(self, product_id: int) -> dict:
        return await self.get(f"/userfields/products/{product_id}")

    async def picture(self, group: str, name_b64: str, width: int) -> tuple[bytes, str]:
        """A product or recipe picture, scaled to fit width. name_b64 is grocy's base64 file name."""
        headers = {"GROCY-API-KEY": self._key, "User-Agent": self._agent}
        params = {"force_serve_as": "picture", "best_fit_width": str(width)}
        try:
            async with self._session.get(
                f"{self.url}/api/files/{group}/{name_b64}", params=params, headers=headers, timeout=TIMEOUT
            ) as res:
                if res.status >= 400:
                    raise BasilError(f"GET picture: HTTP {res.status}", res.status)
                return await res.read(), res.headers.get("Content-Type", "image/jpeg")
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise BasilConnectionError(f"Can't reach {self.url}: {err}") from err

    # ---------------------------------------------------------------- changes

    async def add_shopping_note(self, list_id: int, note: str) -> Any:
        return await self._call(
            "POST", "/objects/shopping_list", body={"shopping_list_id": list_id, "note": note, "amount": 1}
        )

    async def update_shopping_item(self, item_id: int, changes: dict) -> Any:
        return await self._call("PUT", f"/objects/shopping_list/{item_id}", body=changes)

    async def delete_shopping_item(self, item_id: int) -> Any:
        return await self._call("DELETE", f"/objects/shopping_list/{item_id}")

    async def execute_chore(self, chore_id: int, done_by: int | None = None, skipped: bool = False) -> Any:
        body: dict[str, Any] = {}
        if done_by:
            body["done_by"] = done_by
        if skipped:
            body["skipped"] = True
        return await self._call("POST", f"/chores/{chore_id}/execute", body=body)

    async def post(self, path: str, body: Any = None) -> Any:
        return await self._call("POST", path, body=body if body is not None else {})

    async def add_object(self, entity: str, data: dict) -> Any:
        return await self._call("POST", f"/objects/{entity}", body=data)

    async def update_object(self, entity: str, object_id: int, data: dict) -> Any:
        return await self._call("PUT", f"/objects/{entity}/{object_id}", body=data)

    async def delete_object(self, entity: str, object_id: int) -> Any:
        return await self._call("DELETE", f"/objects/{entity}/{object_id}")

    async def stock_action(self, product_id: int, action: str, body: dict) -> Any:
        """add, consume, open or inventory: grocy's /stock/products/{id}/{action}."""
        return await self.post(f"/stock/products/{product_id}/{action}", body)

    async def barcode_action(self, barcode: str, action: str, body: dict) -> Any:
        return await self.post(f"/stock/products/by-barcode/{quote(barcode, safe='')}/{action}", body)
