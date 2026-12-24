"""One calendar of what's coming up in Basil: planned meals, when chores are next due, and when stock is due.

grocy builds its calendar from an iCal feed, which Basil Server doesn't serve, so this one is made from
what Basil reports: the meal plan for whatever weeks the calendar shows, each chore's next due time and
each product's next due date. It shows the modules the account can see.
"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import shape
from .api import BasilError
from .const import MODULE_CHORES, MODULE_MEAL_PLAN, MODULE_STOCK
from .coordinator import BasilConfigEntry, BasilCoordinator, BasilData
from .entity import BasilEntity

PARALLEL_UPDATES = 0
CHORE_LENGTH = timedelta(minutes=30)
MAX_MEAL_DAYS = 400  # the most of the meal plan one look at the calendar fetches


async def async_setup_entry(
    hass: HomeAssistant, entry: BasilConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    if any(coordinator.data.can_view(m) for m in (MODULE_MEAL_PLAN, MODULE_CHORES, MODULE_STOCK)):
        async_add_entities([BasilCalendar(coordinator)])


def _local(when: datetime) -> datetime:
    return when.replace(tzinfo=dt_util.get_default_time_zone()) if when.tzinfo is None else when


def meal_events(days: list[dict]) -> list[CalendarEvent]:
    out = []
    for d in days:
        start = shape.parse_day(d["date"])
        if not start:
            continue
        for m in d["meals"]:
            bits = [m["note"]] if m.get("note") else []
            if m.get("school") and m.get("kids"):
                bits.append("Having it: " + ", ".join(m["kids"]))
            out.append(
                CalendarEvent(
                    start=start,
                    end=start + timedelta(days=1),
                    summary=f"{m['section']}: {m['title']}" if m.get("section") else m["title"],
                    description="\n".join(bits) or None,
                    uid=f"basil-meal-{m['id']}",
                )
            )
    return out


def chore_events(chores: list[dict]) -> list[CalendarEvent]:
    out = []
    for c in chores:
        when = shape.parse_time(c["due"]) if c["state"] not in ("none", "paused") else None
        if not when:
            continue
        description = f"{c['assigned']}’s turn" if c.get("assigned") else None
        if c["date_only"]:
            start: date | datetime = when.date()
            end: date | datetime = when.date() + timedelta(days=1)
        else:
            start = _local(when)
            end = start + CHORE_LENGTH
        out.append(CalendarEvent(start=start, end=end, summary=c["name"], description=description,
                                 uid=f"basil-chore-{c['id']}"))
    return out


def stock_events(in_stock: list[dict]) -> list[CalendarEvent]:
    out = []
    for p in in_stock:
        day = shape.parse_day(p["due"]) if p.get("due") else None
        if not day:
            continue
        where = f" · {p['location']}" if p.get("location") else ""
        out.append(
            CalendarEvent(
                start=day,
                end=day + timedelta(days=1),
                summary=f"{p['name']} due",
                description=f"{p['amount_text']}{where}" or None,
                uid=f"basil-stock-{p['id']}",
            )
        )
    return out


def _span(event: CalendarEvent) -> tuple[datetime, datetime]:
    return event.start_datetime_local, event.end_datetime_local


class BasilCalendar(BasilEntity, CalendarEntity):
    _attr_translation_key = "calendar"

    def __init__(self, coordinator: BasilCoordinator) -> None:
        super().__init__(coordinator, "calendar")

    def _from_data(self, data: BasilData, meals: bool = True) -> list[CalendarEvent]:
        events: list[CalendarEvent] = []
        if meals and data.can_view(MODULE_MEAL_PLAN):
            events += meal_events(data.meal_days)
        if data.can_view(MODULE_CHORES):
            events += chore_events(data.chores)
        if data.can_view(MODULE_STOCK):
            events += stock_events(data.in_stock)
        return events

    @property
    def event(self) -> CalendarEvent | None:
        """What's on now, or next."""
        now = dt_util.now()
        upcoming = [e for e in self._from_data(self.coordinator.data) if _span(e)[1] > now]
        return min(upcoming, key=lambda e: _span(e)[0], default=None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        data = self.coordinator.data
        events = self._from_data(data, meals=False)
        if data.can_view(MODULE_MEAL_PLAN):
            events += await self._meals(dt_util.as_local(start_date).date(), dt_util.as_local(end_date).date())
        return [e for e in events if _span(e)[0] < end_date and _span(e)[1] > start_date]

    async def _meals(self, first: date, last: date) -> list[CalendarEvent]:
        last = min(last, first + timedelta(days=MAX_MEAL_DAYS))
        api = self.coordinator.api
        try:
            entries, sections = await asyncio.gather(
                api.meal_plan(first.isoformat(), last.isoformat()), api.meal_plan_sections()
            )
            recipes, products = await self.coordinator.meal_names(entries)
        except BasilError as err:
            raise HomeAssistantError(f"Basil couldn't send the meal plan: {err}") from err
        days = shape.meal_days(entries, sections, recipes, products, first, (last - first).days + 1)
        return meal_events(days)
