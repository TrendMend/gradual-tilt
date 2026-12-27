"""What the adjustable controls share."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN


class SettingEntity(Entity):
    """A control that stores its value in the routine's options."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, key: str) -> None:
        self._entry = entry
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    def _save(self, value: Any) -> None:
        options = {**self._entry.options, self._key: value}
        if options != dict(self._entry.options):
            # Tells the update listener not to reload or stop a run for this.
            self._entry.runtime_data.own_change = options
            self.hass.config_entries.async_update_entry(self._entry, options=options)
        self.async_write_ha_state()
