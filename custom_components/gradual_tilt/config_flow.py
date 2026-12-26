"""Setup screens: choose what to calculate, fill in the other two, confirm."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_CALC,
    CONF_COVERS,
    CONF_DELAY,
    CONF_IF_INVALID,
    CONF_RETRIES,
    CONF_STEP,
    CONF_TARGET,
    CONF_TOLERANCE,
    CONF_TOTAL,
    CONF_WAIT,
    DOMAIN,
    IF_INVALID_ADJUST,
    IF_INVALID_STOP,
)
from .planner import CALC_STEP, CALC_TOTAL, CALC_WAIT, check_settings
from .runner import plan_covers


def _number(low: float, high: float, unit: str | None = None, step: Any = 1):
    config: dict[str, Any] = {"min": low, "max": high, "step": step, "mode": "box"}
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(selector.NumberSelectorConfig(**config))


def _choice(options: list[str], key: str):
    return selector.SelectSelector(
        selector.SelectSelectorConfig(options=options, translation_key=key)
    )


class _Steps:
    """Screens shared by first-time setup and later editing."""

    _data: dict[str, Any]

    async def _basics(self, step_id: str, user_input, ask_name: bool):
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data.update(user_input)
            if user_input[CONF_COVERS]:
                return await self.async_step_values()
            errors[CONF_COVERS] = "no_covers"

        schema: dict[Any, Any] = {}
        if ask_name:
            schema[vol.Required("name")] = selector.TextSelector()
        schema.update(
            {
                vol.Required(CONF_COVERS): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        multiple=True,
                        filter=selector.EntityFilterSelectorConfig(
                            domain="cover",
                            supported_features=[
                                "cover.CoverEntityFeature.SET_TILT_POSITION"
                            ],
                        ),
                    )
                ),
                vol.Required(CONF_TARGET, default=50): _number(0, 100),
                vol.Required(CONF_TOLERANCE, default=5): _number(0, 10),
                vol.Required(CONF_CALC, default=CALC_WAIT): _choice(
                    [CALC_WAIT, CALC_STEP, CALC_TOTAL], CONF_CALC
                ),
            }
        )
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(schema), self._data
            ),
            errors=errors,
        )

    async def async_step_values(self, user_input=None):
        calc = self._data[CONF_CALC]
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data.update(user_input)
            errors = check_settings(
                calc,
                int(self._data.get(CONF_STEP, 0)),
                float(self._data.get(CONF_WAIT, 0)),
                float(self._data.get(CONF_TOTAL, 0)) * 60,
            )
            if not errors:
                return await self.async_step_confirm()

        schema: dict[Any, Any] = {}
        if calc != CALC_STEP:
            schema[vol.Required(CONF_STEP, default=5)] = _number(1, 100)
        if calc != CALC_WAIT:
            schema[vol.Required(CONF_WAIT, default=60)] = _number(1, 86400, "s")
        if calc != CALC_TOTAL:
            schema[vol.Required(CONF_TOTAL, default=30)] = _number(
                0, 1440, "min", "any"
            )
        schema[vol.Required(CONF_DELAY, default=0)] = _number(0, 86400, "s")
        schema[vol.Required(CONF_RETRIES, default=2)] = _number(0, 5)
        schema[vol.Required(CONF_IF_INVALID, default=IF_INVALID_STOP)] = _choice(
            [IF_INVALID_STOP, IF_INVALID_ADJUST], CONF_IF_INVALID
        )
        return self.async_show_form(
            step_id="values",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(schema), self._data
            ),
            errors=errors,
        )

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self._save()

        lines = []
        for cover, (start, plan) in plan_covers(self.hass, self._data).items():
            if start is None:
                lines.append(f"- {cover}: no tilt position right now")
            elif plan is None:
                lines.append(f"- {cover}: at {start}, within tolerance, will not move")
            else:
                size = -(-abs(int(self._data[CONF_TARGET]) - start) // plan.moves)
                note = f" (note: {plan.problem})" if plan.problem else ""
                length = (
                    f"{plan.duration:.0f} s"
                    if plan.duration < 60
                    else f"{plan.duration / 60:.1f} min"
                )
                lines.append(
                    f"- {cover}: at {start}, {plan.moves} moves of up to {size}, "
                    f"{plan.interval:.0f} s apart, {length} in total{note}"
                )
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={"plan": "\n".join(lines)},
        )

    def _options(self) -> dict[str, Any]:
        """Drop the name and the value that is now calculated."""
        unused = {
            CALC_STEP: CONF_STEP,
            CALC_WAIT: CONF_WAIT,
            CALC_TOTAL: CONF_TOTAL,
        }[self._data[CONF_CALC]]
        return {k: v for k, v in self._data.items() if k not in ("name", unused)}


class GradualTiltConfigFlow(_Steps, ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data = {}

    async def async_step_user(self, user_input=None):
        return await self._basics("user", user_input, ask_name=True)

    def _save(self):
        return self.async_create_entry(
            title=self._data["name"], data={}, options=self._options()
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return GradualTiltOptionsFlow()


class GradualTiltOptionsFlow(_Steps, OptionsFlow):
    def __init__(self) -> None:
        self._data = {}

    async def async_step_init(self, user_input=None):
        if user_input is None:
            self._data = dict(self.config_entry.options)
        return await self._basics("init", user_input, ask_name=False)

    def _save(self):
        return self.async_create_entry(data=self._options())
