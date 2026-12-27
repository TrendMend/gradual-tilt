"""Gradual Tilt: move cover tilt to a target in timed steps."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.start import async_at_started

from .runner import Runner
from .schedule import Scheduler, schedule_store

PLATFORMS = [
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TIME,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runner = Runner(hass, entry)
    entry.runtime_data = runner
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_changed))

    scheduler = Scheduler(hass, entry, runner)
    entry.async_on_unload(scheduler.stop)

    async def _resume(_hass: HomeAssistant) -> None:
        await runner.async_resume()
        await scheduler.async_start()

    # Wait until Home Assistant has started so the covers exist.
    entry.async_on_unload(async_at_started(hass, _resume))
    return True


async def _async_options_changed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    runner = entry.runtime_data
    if runner.own_change == dict(entry.options):
        # A value set from the device page: it applies from the next run.
        runner.own_change = None
        return
    # A run planned with the old settings must not continue.
    await runner.async_stop()
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await Runner(hass, entry).store.async_remove()
    await schedule_store(hass, entry).async_remove()
