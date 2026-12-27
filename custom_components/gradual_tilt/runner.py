"""Runs one routine: each cover moves on its own schedule."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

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
    IF_INVALID_STOP,
    RESUME_GRACE_SECONDS,
    SETTLE_SECONDS,
    STATUS_IDLE,
    STATUS_MISSED,
    STATUS_RUNNING,
)
from .planner import Plan, allowed_slack, first_due_move, make_plan, position

_LOGGER = logging.getLogger(__name__)


def current_position(hass: HomeAssistant, cover: str) -> int | None:
    state = hass.states.get(cover)
    value = None if state is None else state.attributes.get("current_tilt_position")
    return None if value is None else round(float(value))


def plan_covers(
    hass: HomeAssistant, options: dict[str, Any]
) -> dict[str, tuple[int | None, Plan | None]]:
    """For each cover: its position, and its plan if it needs to move."""
    calc = options[CONF_CALC]
    step = int(options.get(CONF_STEP, 0))
    wait = float(options.get(CONF_WAIT, 0))
    total = float(options.get(CONF_TOTAL, 0)) * 60
    target = int(options[CONF_TARGET])
    slack = allowed_slack(int(options[CONF_TOLERANCE]), calc, step)

    result: dict[str, tuple[int | None, Plan | None]] = {}
    for cover in options[CONF_COVERS]:
        start = current_position(hass, cover)
        plan = None
        if start is not None and abs(target - start) > slack:
            plan = make_plan(abs(target - start), calc, step, wait, total)
        result[cover] = (start, plan)
    return result


class Runner:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._task: asyncio.Task | None = None
        self.own_change: dict[str, Any] | None = None
        self.status = STATUS_IDLE
        self.finishes_at: float | None = None
        self._listeners: list[Callable[[], None]] = []

    @callback
    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def _set_status(self, status: str, finishes_at: float | None = None) -> None:
        self.status = status
        self.finishes_at = finishes_at
        for listener in list(self._listeners):
            listener()

    def notify(self, message: str) -> None:
        persistent_notification.async_create(
            self.hass,
            message,
            title=f"Gradual Tilt: {self.entry.title}",
            notification_id=f"{DOMAIN}_{self.entry.entry_id}",
        )

    async def async_start(self, target: int | None = None) -> None:
        """Run towards the routine's target, or the one a schedule gives."""
        options = dict(self.entry.options)
        if target is not None:
            options[CONF_TARGET] = target
        covers = plan_covers(self.hass, options)

        missing = [c for c, (start, _) in covers.items() if start is None]
        if missing:
            self._fail(f"No tilt position from: {', '.join(missing)}")
        problems = [f"{c}: {p.problem}" for c, (_, p) in covers.items() if p and p.problem]
        if problems:
            detail = "; ".join(problems)
            if options[CONF_IF_INVALID] == IF_INVALID_STOP:
                self._fail(f"The settings do not fit, because otherwise {detail}.")
            self.notify(f"Adjusted: {detail}.")

        await self.async_stop()
        run = {
            "started": time.time() + float(options[CONF_DELAY]),
            "target": int(options[CONF_TARGET]),
            "slack": allowed_slack(
                int(options[CONF_TOLERANCE]),
                options[CONF_CALC],
                int(options.get(CONF_STEP, 0)),
            ),
            "covers": {
                cover: {"start": start, "moves": p.moves, "interval": p.interval}
                for cover, (start, p) in covers.items()
                if p is not None
            },
        }
        if not run["covers"]:
            return
        await self.store.async_save(run)
        self._launch(run)

    def _fail(self, message: str) -> None:
        self.notify(message)
        raise HomeAssistantError(message)

    async def async_resume(self) -> None:
        """Continue a run that a restart interrupted."""
        run = await self.store.async_load()
        if not run or self._task:
            return
        longest = max(
            (c["moves"] - 1) * c["interval"] for c in run["covers"].values()
        )
        if time.time() > run["started"] + longest + RESUME_GRACE_SECONDS:
            await self.store.async_remove()
            return
        self._launch(run)

    async def async_stop(self) -> None:
        """Cancel the run and forget it."""
        if self._task and not self._task.done():
            self._task.cancel()
            await asyncio.wait([self._task])
        self._task = None
        await self.store.async_remove()
        self._set_status(STATUS_IDLE)

    def _launch(self, run: dict[str, Any]) -> None:
        longest = max(
            (c["moves"] - 1) * c["interval"] for c in run["covers"].values()
        )
        self._set_status(STATUS_RUNNING, run["started"] + longest)
        # Cancelled automatically on unload, which keeps the saved run for resume.
        self._task = self.entry.async_create_background_task(
            self.hass, self._async_run(run), f"{DOMAIN}_{self.entry.entry_id}"
        )

    async def _async_run(self, run: dict[str, Any]) -> None:
        results = await asyncio.gather(
            *(
                self._async_run_cover(cover, data, run)
                for cover, data in run["covers"].items()
            )
        )
        failed = [message for message in results if message]
        if failed:
            self.notify("Did not reach the target: " + "; ".join(failed))
        await self.store.async_remove()
        self._set_status(STATUS_MISSED if failed else STATUS_IDLE)

    async def _async_run_cover(
        self, cover: str, data: dict[str, Any], run: dict[str, Any]
    ) -> str | None:
        started, target = run["started"], run["target"]
        plan = Plan(data["moves"], data["interval"])
        start = data["start"]
        await asyncio.sleep(max(0, started - time.time()))

        previous = None
        for move in range(first_due_move(time.time() - started, plan), plan.moves + 1):
            due = started + (move - 1) * plan.interval
            await asyncio.sleep(max(0, due - time.time()))
            goal = position(start, target, move, plan.moves)
            if goal != previous:
                await self._async_send(cover, goal)
                previous = goal

        # Saved with the run, so a change made meanwhile waits for the next one.
        slack = run.get("slack", int(self.entry.options[CONF_TOLERANCE]))
        retries = int(self.entry.options[CONF_RETRIES])
        for attempt in range(retries + 1):
            await asyncio.sleep(SETTLE_SECONDS)
            actual = current_position(self.hass, cover)
            if actual is not None and abs(target - actual) <= slack:
                return None
            if attempt < retries:
                await self._async_send(cover, target)
        return f"{cover} is at {actual}"

    async def _async_send(self, cover: str, value: int) -> None:
        try:
            await self.hass.services.async_call(
                "cover",
                "set_cover_tilt_position",
                {"entity_id": cover, "tilt_position": value},
                blocking=True,
            )
        except Exception:  # one unreachable cover must not end the run
            _LOGGER.warning("Could not move %s", cover, exc_info=True)
