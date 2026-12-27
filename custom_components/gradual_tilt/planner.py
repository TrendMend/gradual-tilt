"""Calculations only. No Home Assistant imports, so this can be tested alone."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from math import ceil, floor

CALC_TOTAL = "total"  # given step and wait
CALC_WAIT = "wait"  # given total and step
CALC_STEP = "step"  # given total and wait

MAX_RUN_SECONDS = 86400
FULL_RANGE = 100
# How late a schedule may still fire, for the case where nothing has to move first.
LATE_SECONDS = 60


@dataclass(frozen=True)
class Plan:
    moves: int
    interval: float
    problem: str | None = None

    @property
    def duration(self) -> float:
        return (self.moves - 1) * self.interval


def check_settings(calc: str, step: int, wait: float, total: float) -> dict[str, str]:
    """Reject settings that cannot work whatever position a cover starts at.

    wait and total are in seconds. Returns {field: error_key}.
    """
    errors: dict[str, str] = {}
    if calc != CALC_STEP and not 1 <= step <= FULL_RANGE:
        errors["step_size"] = "step_range"
    if calc != CALC_WAIT and not 1 <= wait <= MAX_RUN_SECONDS:
        errors["wait_seconds"] = "wait_range"
    if calc != CALC_TOTAL and not 0 < total <= MAX_RUN_SECONDS:
        errors["total_minutes"] = "total_range"
    if errors:
        return errors

    if calc == CALC_TOTAL and (ceil(FULL_RANGE / step) - 1) * wait > MAX_RUN_SECONDS:
        errors["wait_seconds"] = "over_a_day"
    if calc == CALC_WAIT and total < ceil(FULL_RANGE / step) - 1:
        errors["total_minutes"] = "too_many_moves"
    if calc == CALC_STEP:
        if wait > total:
            errors["wait_seconds"] = "wait_over_total"
        elif floor(total / wait + 1e-9) + 1 > FULL_RANGE:
            errors["wait_seconds"] = "wait_too_short"
    return errors


def allowed_slack(tolerance: int, calc: str, step: int) -> int:
    """Tolerance is kept below the step size so a full step always moves."""
    return tolerance if calc == CALC_STEP else min(tolerance, step - 1)


def make_plan(distance: int, calc: str, step: int, wait: float, total: float) -> Plan:
    """Plan one cover's run. distance must be at least 1.

    The plan always works. problem is set when it differs from what was asked.
    """
    if calc == CALC_STEP:
        wanted = floor(total / wait + 1e-9) + 1
    else:
        wanted = ceil(distance / step)

    moves = max(min(wanted, distance), 1)
    problem = None

    if calc == CALC_TOTAL:
        interval = min(wait, MAX_RUN_SECONDS / max(moves - 1, 1))
        if interval < wait:
            problem = "the wait was shortened to finish within 24 hours"
    else:
        if calc == CALC_WAIT:
            fits = int(total) + 1
            if moves > fits:
                moves = fits
                problem = "the step was enlarged to fit the total time"
        elif wanted > distance > 1:
            problem = "the wait was lengthened because there are too few positions"
        interval = total / (moves - 1) if moves > 1 else 0.0

    return Plan(moves, interval if moves > 1 else 0.0, problem)


def position(start: int, target: int, move: int, moves: int) -> int:
    """Position after `move` of `moves`, measured from the start to avoid drift."""
    return floor(start + (target - start) * move / moves + 0.5)


def first_due_move(elapsed: float, plan: Plan) -> int:
    """The move to send when starting or resuming. Missed moves are skipped."""
    if plan.interval <= 0:
        return 1
    return max(1, min(plan.moves, int(elapsed // plan.interval) + 1))


def next_due(now: datetime, at: time) -> datetime:
    """The next time a schedule should be reached, in the zone of now."""
    due = datetime.combine(now.date(), at, tzinfo=now.tzinfo)
    if due.timestamp() < now.timestamp() - LATE_SECONDS:
        due = datetime.combine(now.date() + timedelta(days=1), at, tzinfo=now.tzinfo)
    return due
