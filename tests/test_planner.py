"""Run with: py tests/test_planner.py"""

import pathlib
import sys
import unittest
from datetime import datetime, time

sys.path.insert(
    0, str(pathlib.Path(__file__).parents[1] / "custom_components" / "gradual_tilt")
)

from planner import (  # noqa: E402
    CALC_STEP,
    CALC_TOTAL,
    CALC_WAIT,
    MAX_RUN_SECONDS,
    Plan,
    allowed_slack,
    check_settings,
    first_due_move,
    make_plan,
    next_due,
    position,
)


class PlannerTest(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(make_plan(20, CALC_WAIT, 5, 0, 1800), Plan(4, 600.0))
        self.assertEqual(make_plan(22, CALC_TOTAL, 5, 60, 0), Plan(5, 60))
        self.assertEqual(make_plan(50, CALC_STEP, 0, 480, 1800), Plan(4, 600.0))

    def test_every_plan_is_sound(self):
        for calc in (CALC_TOTAL, CALC_WAIT, CALC_STEP):
            for distance in range(1, 101):
                for step in (1, 2, 5, 7, 33, 100):
                    for wait in (1, 7, 480, 86400):
                        for total in (1, 6, 42, 1800, 86400):
                            plan = make_plan(distance, calc, step, wait, total)
                            self.assertTrue(1 <= plan.moves <= distance)
                            self.assertLessEqual(plan.duration, MAX_RUN_SECONDS + 1e-6)
                            if calc != CALC_TOTAL and plan.moves > 1:
                                self.assertAlmostEqual(plan.duration, total)
                            if calc != CALC_STEP and not plan.problem:
                                self.assertLessEqual(-(-distance // plan.moves), step)

    def test_positions_move_every_time_and_land_on_target(self):
        for start in range(101):
            for target in range(101):
                distance = abs(target - start)
                for moves in {1, 2, 3, 7, distance}:
                    if not 1 <= moves <= distance:
                        continue
                    seen = [start] + [
                        position(start, target, k, moves) for k in range(1, moves + 1)
                    ]
                    self.assertEqual(seen[-1], target)
                    self.assertEqual(len(set(seen)), moves + 1)

    def test_setting_checks(self):
        self.assertEqual(check_settings(CALC_WAIT, 5, 0, 1800), {})
        self.assertIn("total_minutes", check_settings(CALC_WAIT, 1, 0, 60))
        self.assertIn("wait_seconds", check_settings(CALC_STEP, 0, 120, 60))
        self.assertIn("wait_seconds", check_settings(CALC_STEP, 0, 1, 1800))
        self.assertIn("wait_seconds", check_settings(CALC_TOTAL, 1, 3600, 0))
        self.assertIn("step_size", check_settings(CALC_TOTAL, 0, 60, 0))

    def test_tolerance_stays_below_step(self):
        self.assertEqual(allowed_slack(5, CALC_WAIT, 5), 4)
        self.assertEqual(allowed_slack(5, CALC_WAIT, 1), 0)
        self.assertEqual(allowed_slack(5, CALC_STEP, 0), 5)

    def test_resume_skips_missed_moves(self):
        plan = Plan(4, 600.0)
        self.assertEqual(first_due_move(0, plan), 1)
        self.assertEqual(first_due_move(1300, plan), 3)
        self.assertEqual(first_due_move(99999, plan), 4)

    def test_next_due(self):
        now = datetime(2026, 12, 26, 7, 0, 30)
        # Just passed still counts as today; longer ago means tomorrow.
        self.assertEqual(next_due(now, time(7)), datetime(2026, 12, 26, 7))
        self.assertEqual(next_due(now, time(6)), datetime(2026, 12, 27, 6))
        self.assertEqual(next_due(now, time(21)), datetime(2026, 12, 26, 21))


if __name__ == "__main__":
    unittest.main()
