"""The base for Basil's entities: one device per Basil Server."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import BasilCoordinator


class BasilEntity(CoordinatorEntity[BasilCoordinator]):
    _attr_has_entity_name = True
    # lists can be long: keep them out of the recorder's history
    _unrecorded_attributes = frozenset({"items", "days", "lists"})

    module: str = ""

    def __init__(self, coordinator: BasilCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=NAME,
            manufacturer="Basil",
            model="Basil Server" if coordinator.server_name == "basil-server" else "grocy",
            sw_version=coordinator.server_version,
            configuration_url=coordinator.api.url,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        data = self.coordinator.data
        return super().available and data is not None and (not self.module or data.can_view(self.module))
