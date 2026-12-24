"""Counts for the dashboard: stock (on hand, expired, overdue, due soon, low), recipes, meals and chores."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import shape
from .const import MODULE_CHORES, MODULE_MEAL_PLAN, MODULE_RECIPES, MODULE_STOCK
from .coordinator import BasilConfigEntry, BasilData
from .entity import BasilEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BasilSensorDescription(SensorEntityDescription):
    module: str
    items: Callable[[BasilData], list[dict]]
    extra: Callable[[BasilData], dict[str, Any]] | None = None


def _today(data: BasilData) -> list[dict]:
    return data.meal_days[0]["meals"] if data.meal_days else []


SENSORS = (
    BasilSensorDescription(key="expired", translation_key="expired", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("expired", [])),
    BasilSensorDescription(key="overdue", translation_key="overdue", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("overdue", [])),
    BasilSensorDescription(key="due_soon", translation_key="due_soon", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("due_soon", [])),
    BasilSensorDescription(key="low_stock", translation_key="low_stock", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("low", [])),
    BasilSensorDescription(key="meals_today", translation_key="meals_today", module=MODULE_MEAL_PLAN,
                           items=_today, extra=lambda d: {"days": d.meal_days}),
    BasilSensorDescription(key="chores_due", translation_key="chores_due", module=MODULE_CHORES,
                           items=lambda d: shape.chores_due(d.chores)),
    BasilSensorDescription(key="in_stock", translation_key="in_stock", module=MODULE_STOCK,
                           items=lambda d: d.in_stock),
    BasilSensorDescription(key="recipes", translation_key="recipes", module=MODULE_RECIPES,
                           items=lambda d: d.recipes),
    BasilSensorDescription(key="meals_planned", translation_key="meals_planned", module=MODULE_MEAL_PLAN,
                           items=lambda d: [m | {"date": day["date"]} for day in d.meal_days for m in day["meals"]]),
    BasilSensorDescription(key="chores", translation_key="chores", module=MODULE_CHORES,
                           items=lambda d: d.chores),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: BasilConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        BasilSensor(coordinator, d) for d in SENSORS if coordinator.data.can_view(d.module)
    )


class BasilSensor(BasilEntity, SensorEntity):
    entity_description: BasilSensorDescription
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator, description: BasilSensorDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self.module = description.module

    @property
    def native_value(self) -> int:
        return len(self.entity_description.items(self.coordinator.data))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        attrs: dict[str, Any] = {"items": self.entity_description.items(data)}
        if self.entity_description.extra:
            attrs.update(self.entity_description.extra(data))
        return attrs
