"""Polls Basil Server and keeps the latest shopping lists, stock, meal plan and chores."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import shape
from .pictures import picture_url
from .api import BasilApi, BasilAuthError, BasilError, BasilForbidden
from .const import (
    CONF_DUE_SOON_DAYS,
    CONF_MEAL_DAYS,
    CONF_SCAN_INTERVAL,
    DEFAULT_DUE_SOON_DAYS,
    DEFAULT_MEAL_DAYS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MODULE_CHORES,
    MODULE_MEAL_PLAN,
    MODULE_RECIPES,
    MODULE_SHOPPING,
    MODULE_STOCK,
    MODULES,
)

_LOGGER = logging.getLogger(__name__)

LEVELS = ("none", "view", "edit", "manage")
NAMES_MAX_AGE = 1800  # seconds
DONE_LOG_DAYS = 90  # how far back the chore log is read for when each chore was last done


@dataclass
class BasilData:
    modules: dict[str, str] = field(default_factory=dict)
    shopping_lists: list[dict] = field(default_factory=list)
    stock: dict[str, list[dict]] = field(default_factory=dict)
    in_stock: list[dict] = field(default_factory=list)
    recipes: list[dict] = field(default_factory=list)
    meal_days: list[dict] = field(default_factory=list)
    chores: list[dict] = field(default_factory=list)

    def level(self, module: str) -> str:
        return self.modules.get(module, "none")

    def can_view(self, module: str) -> bool:
        return self.level(module) != "none"

    def can_edit(self, module: str) -> bool:
        return LEVELS.index(self.level(module)) >= LEVELS.index("edit") if self.level(module) in LEVELS else False


type BasilConfigEntry = ConfigEntry[BasilCoordinator]


class BasilCoordinator(DataUpdateCoordinator[BasilData]):
    config_entry: BasilConfigEntry

    def __init__(self, hass: HomeAssistant, entry: BasilConfigEntry, api: BasilApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
        )
        self.api = api
        self.server_version: str | None = None
        self.server_name: str | None = None
        self._recipes: dict[int, str] = {}
        self._recipes_at = 0.0
        self._products: dict[int, str] = {}

    async def _async_setup(self) -> None:
        try:
            info = await self.api.system_info()
        except BasilAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BasilError as err:
            raise UpdateFailed(str(err)) from err
        server = info.get("server") or {}
        self.server_name = server.get("name") or "grocy"
        self.server_version = server.get("version") or (info.get("grocy_version") or {}).get("Version")

    async def _async_update_data(self) -> BasilData:
        try:
            return await self._fetch()
        except BasilAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BasilError as err:
            raise UpdateFailed(str(err)) from err

    async def _fetch(self) -> BasilData:
        options = self.config_entry.options
        modules = await self.api.modules()
        if modules is None:  # plain grocy: no module access, everything is open
            modules = {m: "edit" for m in MODULES}
        data = BasilData(modules={m: modules.get(m, "none") for m in MODULES})
        now = dt_util.now().replace(tzinfo=None)
        today = now.date()

        async def shopping() -> None:
            lists, items = await asyncio.gather(self.api.shopping_lists(), self.api.shopping_items())
            data.shopping_lists = shape.shopping_lists(lists, items)

        async def stock() -> None:
            days = int(options.get(CONF_DUE_SOON_DAYS, DEFAULT_DUE_SOON_DAYS))
            volatile, current, locations, units = await asyncio.gather(
                self.api.volatile(days), self.api.stock_current(), self.api.locations(), self.api.quantity_units()
            )
            data.stock = shape.stock(volatile, locations, units)
            data.in_stock = shape.stock_current(current, locations, units, self.picture)

        async def recipes() -> None:
            rows, fulfillment = await asyncio.gather(self.api.recipes(), self.api.recipes_fulfillment())
            data.recipes = shape.recipes(rows, fulfillment, self.picture)

        async def meals() -> None:
            days = int(options.get(CONF_MEAL_DAYS, DEFAULT_MEAL_DAYS))
            last = today + timedelta(days=days - 1)
            entries, sections = await asyncio.gather(
                self.api.meal_plan(today.isoformat(), last.isoformat()), self.api.meal_plan_sections()
            )
            await self._names_for(entries)
            data.meal_days = shape.meal_days(entries, sections, self._recipes, self._products, today, days)

        async def chores() -> None:
            since = (today - timedelta(days=DONE_LOG_DAYS)).isoformat()
            current, definitions, done = await asyncio.gather(
                self.api.chores(), self.api.chore_definitions(), self.api.chores_done_since(since)
            )
            data.chores = shape.chores(current, now, definitions, done, since)

        jobs = {MODULE_SHOPPING: shopping, MODULE_STOCK: stock, MODULE_RECIPES: recipes, MODULE_MEAL_PLAN: meals,
                MODULE_CHORES: chores}
        wanted = [(m, job) for m, job in jobs.items() if data.can_view(m)]
        results = await asyncio.gather(*(job() for _, job in wanted), return_exceptions=True)
        for (module, _), result in zip(wanted, results):
            if isinstance(result, BasilForbidden):
                # access changed since the last poll: hide it until it's back
                _LOGGER.debug("Basil refused %s: %s", module, result)
                data.modules[module] = "none"
            elif isinstance(result, BaseException):
                raise result
        return data

    def picture(self, group: str, file_name: str | None) -> str | None:
        return picture_url(self.hass, self.config_entry.entry_id, group, file_name)

    async def meal_names(self, entries: list[dict]) -> tuple[dict[int, str], dict[int, str]]:
        """Recipe and product names for these meal plan entries (for the calendar's other weeks)."""
        await self._names_for(entries)
        return self._recipes, self._products

    async def _names_for(self, entries: list[dict]) -> None:
        """Recipe and product names for the meal plan, kept between polls and fetched again every half hour."""
        if time.monotonic() - self._recipes_at > NAMES_MAX_AGE:
            self._recipes, self._products, self._recipes_at = {}, {}, time.monotonic()
        recipe_ids = {int(e["recipe_id"]) for e in entries if e.get("type") == "recipe" and e.get("recipe_id")}
        if recipe_ids - set(self._recipes):
            self._recipes = {int(r["id"]): r.get("name") or "" for r in await self.api.recipes()}
        for pid in {int(e["product_id"]) for e in entries if e.get("type") == "product" and e.get("product_id")}:
            if pid not in self._products:
                try:
                    self._products[pid] = (await self.api.product(pid)).get("name") or ""
                except BasilError:
                    self._products[pid] = ""
