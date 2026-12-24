"""On while there's something to deal with: expired, overdue, due soon or low stock, and chores overdue."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import MODULE_CHORES, MODULE_STOCK
from .coordinator import BasilConfigEntry, BasilData
from .entity import BasilEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class BasilBinaryDescription(BinarySensorEntityDescription):
    module: str
    items: Callable[[BasilData], list[dict]]


BINARY_SENSORS = (
    BasilBinaryDescription(key="has_expired", translation_key="has_expired", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("expired", [])),
    BasilBinaryDescription(key="has_overdue", translation_key="has_overdue", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("overdue", [])),
    BasilBinaryDescription(key="has_due_soon", translation_key="has_due_soon", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("due_soon", [])),
    BasilBinaryDescription(key="has_low_stock", translation_key="has_low_stock", module=MODULE_STOCK,
                           items=lambda d: d.stock.get("low", [])),
    BasilBinaryDescription(key="has_overdue_chores", translation_key="has_overdue_chores", module=MODULE_CHORES,
                           items=lambda d: [c for c in d.chores if c["state"] == "overdue"]),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: BasilConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        BasilBinarySensor(coordinator, d) for d in BINARY_SENSORS if coordinator.data.can_view(d.module)
    )


class BasilBinarySensor(BasilEntity, BinarySensorEntity):
    entity_description: BasilBinaryDescription

    def __init__(self, coordinator, description: BasilBinaryDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self.module = description.module

    @property
    def is_on(self) -> bool:
        return bool(self.entity_description.items(self.coordinator.data))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        items = self.entity_description.items(self.coordinator.data)
        return {"count": len(items), "names": [i["name"] for i in items]}
