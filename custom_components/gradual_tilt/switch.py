"""Turns each optional schedule on or off."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import SCHEDULES, schedule_key
from .entity import SettingEntity
from .schedule import schedule_value


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(ScheduleSwitch(entry, slot) for slot in SCHEDULES)


class ScheduleSwitch(SettingEntity, SwitchEntity):
    def __init__(self, entry: ConfigEntry, slot: str) -> None:
        super().__init__(entry, schedule_key(slot, "enabled"))
        self._slot = slot

    @property
    def is_on(self) -> bool:
        return schedule_value(self._entry, self._slot, "enabled")

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._save(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._save(False)
