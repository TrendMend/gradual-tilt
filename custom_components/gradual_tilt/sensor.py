"""Status and finish time of each routine."""

from __future__ import annotations

from datetime import UTC, datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, STATUSES


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([StatusSensor(entry), FinishSensor(entry)])


class _RoutineSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        self._entry = entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self._entry.runtime_data.add_listener(self.async_write_ha_state)
        )


class StatusSensor(_RoutineSensor):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUSES

    def __init__(self, entry: ConfigEntry) -> None:
        super().__init__(entry, "status")

    @property
    def native_value(self) -> str:
        return self._entry.runtime_data.status


class FinishSensor(_RoutineSensor):
    """When the last move is due. Unknown while nothing is running."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, entry: ConfigEntry) -> None:
        super().__init__(entry, "finishes_at")

    @property
    def native_value(self) -> datetime | None:
        at = self._entry.runtime_data.finishes_at
        return None if at is None else datetime.fromtimestamp(at, UTC)
