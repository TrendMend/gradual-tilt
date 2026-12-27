"""Optional daily schedules: start early enough to finish at the chosen time."""

from __future__ import annotations

import logging
from datetime import datetime, time, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DELAY,
    CONF_TARGET,
    DOMAIN,
    SCHEDULE_DEFAULTS,
    SCHEDULES,
    schedule_key,
)
from .planner import next_due
from .runner import Runner, plan_covers

_LOGGER = logging.getLogger(__name__)

CHECK_EVERY = timedelta(seconds=5)


def schedule_value(entry: ConfigEntry, slot: str, what: str):
    return entry.options.get(schedule_key(slot, what), SCHEDULE_DEFAULTS[slot][what])


def schedule_store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, str]]:
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}.schedule")


class Scheduler:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, runner: Runner) -> None:
        self.hass = hass
        self.entry = entry
        self.runner = runner
        self.store = schedule_store(hass, entry)
        # Which occurrence each schedule last started, so it starts only once.
        self._done: dict[str, str] = {}
        self._busy = False
        self._unsub: CALLBACK_TYPE | None = None

    async def async_start(self) -> None:
        self._done = await self.store.async_load() or {}
        self._unsub = async_track_time_interval(self.hass, self._async_check, CHECK_EVERY)

    @callback
    def stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    async def _async_check(self, _now: datetime) -> None:
        if self._busy:
            return
        self._busy = True
        try:
            for slot in SCHEDULES:
                if schedule_value(self.entry, slot, "enabled"):
                    await self._async_check_slot(slot)
        finally:
            self._busy = False

    async def _async_check_slot(self, slot: str) -> None:
        now = dt_util.now()
        due = next_due(
            now, time.fromisoformat(schedule_value(self.entry, slot, "time"))
        )
        if self._done.get(slot) == due.isoformat():
            return

        target = int(schedule_value(self.entry, slot, "target"))
        options = {**self.entry.options, CONF_TARGET: target}
        longest = max(
            (p.duration for _, p in plan_covers(self.hass, options).values() if p),
            default=None,
        )
        # With nothing to move there is no run, so wait for the time itself.
        lead = 0 if longest is None else longest + float(options[CONF_DELAY])
        if now.timestamp() < due.timestamp() - lead:
            return

        self._done[slot] = due.isoformat()
        await self.store.async_save(self._done)
        try:
            await self.runner.async_start(target)
        except HomeAssistantError as err:  # already shown as a notification
            _LOGGER.warning("Scheduled %s did not start: %s", slot, err)
