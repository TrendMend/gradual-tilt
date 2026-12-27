"""Adjustable target and timing for each routine, used at its next run."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_CALC,
    CONF_STEP,
    CONF_TARGET,
    CONF_TOLERANCE,
    CONF_TOTAL,
    CONF_WAIT,
    SCHEDULES,
    schedule_key,
)
from .entity import SettingEntity
from .planner import CALC_STEP, CALC_TOTAL, CALC_WAIT, check_settings
from .schedule import schedule_value

# key: (min, max, step, unit, the calculation that works it out for you)
NUMBERS = {
    CONF_TARGET: (0, 100, 1, None, None),
    CONF_TOLERANCE: (0, 10, 1, None, None),
    CONF_STEP: (1, 100, 1, None, CALC_STEP),
    CONF_WAIT: (1, 86400, 1, "s", CALC_WAIT),
    CONF_TOTAL: (0.1, 1440, 0.1, "min", CALC_TOTAL),
}

ERRORS = {
    "over_a_day": "A full-range move would take over 24 hours.",
    "too_many_moves": "Too many moves for this time. Raise the step size or total time.",
    "wait_over_total": "The wait would be longer than the total time.",
    "wait_too_short": "This needs more than 100 moves. Raise the wait or lower the total time.",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    calc = entry.options[CONF_CALC]
    async_add_entities(
        RoutineNumber(entry, key)
        for key, spec in NUMBERS.items()
        if spec[4] != calc
    )
    async_add_entities(ScheduleTarget(entry, slot) for slot in SCHEDULES)


class RoutineNumber(SettingEntity, NumberEntity):
    def __init__(self, entry: ConfigEntry, key: str) -> None:
        low, high, step, unit, _ = NUMBERS[key]
        super().__init__(entry, key)
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_native_step = step
        self._attr_native_unit_of_measurement = unit
        self._attr_mode = NumberMode.SLIDER if key == CONF_TARGET else NumberMode.BOX

    @property
    def native_value(self) -> float:
        return self._entry.options[self._key]

    async def async_set_native_value(self, value: float) -> None:
        options = {**self._entry.options, self._key: value}
        errors = check_settings(
            options[CONF_CALC],
            int(options.get(CONF_STEP, 0)),
            float(options.get(CONF_WAIT, 0)),
            float(options.get(CONF_TOTAL, 0)) * 60,
        )
        if errors:
            raise ServiceValidationError(ERRORS.get(next(iter(errors.values())), "Invalid value"))
        self._save(value)


class ScheduleTarget(SettingEntity, NumberEntity):
    """Where the covers should be at the scheduled time."""

    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, entry: ConfigEntry, slot: str) -> None:
        super().__init__(entry, schedule_key(slot, "target"))
        self._slot = slot

    @property
    def native_value(self) -> float:
        return schedule_value(self._entry, self._slot, "target")

    async def async_set_native_value(self, value: float) -> None:
        self._save(value)
