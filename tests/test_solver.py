"""PuLP migration regressions: real CBC, warm starts, and failed solves."""

import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fieldpick"))

import pulp
import pandas as pd
import pulpFall
from pulpFunctions import NoFeasibleSolution, same_opponent, solveMe


class SolverTests(unittest.TestCase):
    def test_saved_seed_matches_slots_not_dataframe_indices_and_remains_a_hint(self):
        p = pulp.LpProblem("seed", pulp.LpMinimize)
        x = p.add_variable("home_A", cat="Binary")
        y = p.add_variable("home_B", cat="Binary")
        work = pd.DataFrame([{"Date": "2026-09-13", "Full_Field": "Field A", "Start": "09:00", "End": "12:00"}], index=[42])
        seed = work.reset_index(drop=True).assign(Home_Team="A", Away_Team="B")
        self.assertTrue(pulpFall._seed_variables({(42, "A", "B"): x, (42, "B", "A"): y}, work, seed))
        self.assertEqual((x.value(), y.value()), (1, 0))
        self.assertEqual((x.lowBound, x.upBound), (0, 1))
        p += x + y == 1
        p += y  # Seed is already the optimum for this model.
        solveMe(p, work, warm=True)
        self.assertEqual(x.value(), 1)
        p += x == 0  # Changed rules may override the seed; it is not fixed.
        solveMe(p, work, warm=True)
        self.assertEqual((x.value(), y.value()), (0, 1))

    def test_seed_rejects_duplicate_physical_slots(self):
        seed = pd.DataFrame([{"Date": "2026-09-13", "Full_Field": "Field A", "Start": "09:00", "End": "12:00",
                              "Home_Team": "A", "Away_Team": "B"}] * 2)
        with self.assertRaisesRegex(ValueError, "multiple games"):
            pulpFall._seed_variables({}, seed, seed)

    def model(self):
        p = pulp.LpProblem("test", pulp.LpMinimize)
        x = p.add_variable("x", cat="Binary")
        p += x >= 1
        p += x
        return p, x

    def test_real_cbc_and_warm_start(self):
        p, x = self.model()
        solveMe(p, None)
        self.assertEqual(x.value(), 1)
        x.setInitialValue(1)
        solveMe(p, None, warm=True)
        self.assertTrue(p.valid(1e-5))

    def test_infeasible_model_is_rejected(self):
        p, x = self.model()
        p += x <= 0
        with self.assertRaises(NoFeasibleSolution):
            solveMe(p, None)

    def test_shared_opponent_constraint_rejects_repeat(self):
        p = pulp.LpProblem("repeat", pulp.LpMinimize)
        slots = p.add_variable_dicts("games", [(i, a, b) for i in (0, 1)
                                             for a in ("A", "B") for b in ("A", "B") if a != b], cat="Binary")
        same_opponent(p, slots, ["A", "B"], [0, 1])
        p += slots[0, "A", "B"] == 1
        p += slots[1, "B", "A"] == 1
        with self.assertRaises(NoFeasibleSolution):
            solveMe(p, None)

    def test_timeout_accepts_only_valid_incumbent(self):
        for has_solution, value, accepted in [(False, 1, False), (True, .5, False), (True, 1, True)]:
            with self.subTest(has_solution=has_solution, value=value):
                p, x = self.model()
                x.varValue = value
                stats = SimpleNamespace(status=pulp.LpSolveStatus.TimeLimit,
                                        status_str="TimeLimit", has_solution=has_solution)
                with patch.object(p, "solve", return_value=stats):
                    if accepted:
                        solveMe(p, None)
                    else:
                        with self.assertRaises(NoFeasibleSolution):
                            solveMe(p, None)

    def test_two_phase_objective_and_field_lock(self):
        p = pulp.LpProblem("two_phase", pulp.LpMinimize)
        x = p.add_variable("x", cat="Binary")
        y = p.add_variable("y", cat="Binary")
        p += x + y == 1
        penalties = pulpFall._tiered_penalty(p, x + y, 1, "field")
        with patch.dict(os.environ, {"PATH": os.environ["PATH"], "FALL_QUIET": "1"}, clear=True):
            pulpFall._solve_balanced(p, {0: x, 1: y}, None, penalties, [x],
                                     field_locks=[x + y], p2_default=10)
        self.assertEqual((x.value(), y.value()), (0, 1))
        self.assertTrue(p.valid(1e-5))

    def test_failed_phase_two_restores_all_phase_one_values(self):
        p, x = self.model()
        penalties = pulpFall._tiered_penalty(p, x, 1, "field")
        calls = 0

        def solve_or_fail(prob, work, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return solveMe(prob, work, **kwargs)
            for variable in prob.variables():
                variable.varValue = None
            raise NoFeasibleSolution("no phase-two incumbent")

        with patch.dict(os.environ, {"PATH": os.environ["PATH"], "FALL_QUIET": "1"}, clear=True), patch.object(pulpFall, "solveMe", side_effect=solve_or_fail):
            pulpFall._solve_balanced(p, {0: x}, None, penalties, [x], field_locks=[x])
        self.assertEqual(calls, 2)
        self.assertEqual(x.value(), 1)
        self.assertTrue(p.valid(1e-5))


if __name__ == "__main__":
    unittest.main()
