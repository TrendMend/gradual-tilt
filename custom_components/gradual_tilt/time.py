"""When each optional schedule should be reached."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import SCHEDULES, schedule_key
from .entity import SettingEntity
from .schedule import schedule_value


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(ScheduleTime(entry, slot) for slot in SCHEDULES)


class ScheduleTime(SettingEntity, TimeEntity):
    def __init__(self, entry: ConfigEntry, slot: str) -> None:
        super().__init__(entry, schedule_key(slot, "time"))
        self._slot = slot

    @property
    def native_value(self) -> time:
        return time.fromisoformat(schedule_value(self._entry, self._slot, "time"))

    async def async_set_value(self, value: time) -> None:
        self._save(value.isoformat())
