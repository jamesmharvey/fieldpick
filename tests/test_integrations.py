"""Headless calendar/model construction and Google Sheets request compatibility."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "fieldpick"))

import gspread
from gspread.http_client import HTTPClient
import pandas as pd
import gsheets
import pulpFall


class CalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        for stage in ("create-teams.py", "create-calendar.py"):
            subprocess.run([sys.executable, str(ROOT / "fieldpick" / stage)],
                           cwd=cls.scratch.name, check=True, capture_output=True)
        cls.calendar = pd.read_pickle(Path(cls.scratch.name) / "data/calendar.pkl")
        cls.teams = pd.read_pickle(Path(cls.scratch.name) / "data/teams.pkl")

    def test_promoted_field_layout_and_slot_counts(self):
        c = self.calendar
        self.assertEqual(len(c), 369)
        self.assertFalse(c.duplicated(["Date", "Full_Field", "Start"]).any())
        lf = c[(c.Intended_Division == "Lower Farm") & (c.Start == "14:00")]
        self.assertEqual(len(lf), 9)
        self.assertEqual(set(lf.loc[lf.Location == "Laurel Hill", "Week_Name"]), {"Week 2", "Week 9"})
        self.assertEqual((lf.Location == "Larsen").sum(), 7)
        uf = c[(c.Intended_Division == "Upper Farm") & c.Location.isin(["Larsen", "Laurel Hill"])]
        self.assertEqual(set(uf.loc[uf.Location == "Larsen", "Week_Name"]), {"Week 2", "Week 9"})

    def test_every_fall_model_builds_and_serializes(self):
        class ModelBuilt(Exception):
            pass

        def capture_model(prob, work, **kwargs):
            self.assertGreater(len(prob.variables()), 0)
            self.assertGreater(len(prob.constraints()), 0)
            prob.writeMPS(str(Path(self.scratch.name) / "model.mps"), rename=True)
            raise ModelBuilt

        with patch.object(pulpFall, "solveMe", side_effect=capture_model), redirect_stdout(io.StringIO()):
            for group in pulpFall.SOLVE_PLAN:
                with self.subTest(group=group), self.assertRaises(ModelBuilt):
                    pulpFall.solve_combined(group, self.calendar.copy(), self.teams)
            with self.subTest(group="Juniors/Seniors"), self.assertRaises(ModelBuilt):
                pulpFall.solve_jr_sr(self.calendar.copy(), self.teams)

    def test_coach_exception_does_not_cover_other_weeks_or_pairs(self):
        cases = [("Week 1", "AAA_05", "TeeBall_04", True),
                 ("Week 2", "AAA_05", "TeeBall_04", False),
                 ("Week 1", "LowerFarm_01", "TeeBall_09", False)]
        for week, a, b, accepted in cases:
            with self.subTest(week=week, pair=(a, b)):
                c = self.calendar.copy()
                rows = c.index[c.Week_Name == week][:2]
                for idx, team in zip(rows, (a, b)):
                    c.loc[idx, ["Home_Team", "Away_Team", "Start", "End"]] = [team, "Other_01", "09:00", "12:00"]
                c.to_pickle(Path(self.scratch.name) / "data/calendar.pkl")
                result = subprocess.run([sys.executable, str(ROOT / "fieldpick/checks.py")],
                                        cwd=self.scratch.name, text=True, capture_output=True)
                # Deliberately incomplete fixture fails the division checks; inspect
                # the actual coach diagnostic to verify the exemption stays narrow.
                self.assertEqual(result.returncode, 1)
                marker = "ACCEPTED opening-day overlap" if accepted else "OVERLAP"
                self.assertIn(f"{marker} {a} / {b} in {week}", result.stdout)

    def test_coupled_coaches_have_every_overlap_constraint(self):
        class ModelBuilt(Exception):
            pass

        def verify_constraints(prob, work, **kwargs):
            by_name = {c.name: c for c in prob.constraints()}
            variables = {v.name: v for v in prob.variables()}
            for a, b in pulpFall.ACTIVE_CONFLICTS:
                da, db = pulpFall._div_of(a), pulpFall._div_of(b)
                if da not in group or db not in group:
                    continue
                count = 0
                for i, ra in work[work.Intended_Division == da].iterrows():
                    for j, rb in work[work.Intended_Division == db].iterrows():
                        if ra.Date != rb.Date or ra.Start >= rb.End or rb.Start >= ra.End:
                            continue
                        name = f"co_{a}_{b}_{i}_{j}"
                        self.assertIn(name, by_name)
                        constraint = by_name[name]
                        for v, _ in constraint.items():
                            v.varValue = 0
                        # Force each coach's team into the overlapping slots;
                        # the individual no-overlap constraint must reject them.
                        for slot, team in ((i, a), (j, b)):
                            v = next(v for v in variables.values() if v.name.startswith(f"S_{slot}_{team}_"))
                            v.varValue = 1
                        self.assertFalse(constraint.valid(1e-5))
                        count += 1
                self.assertGreater(count, 0)
            raise ModelBuilt

        with patch.object(pulpFall, "solveMe", side_effect=verify_constraints), redirect_stdout(io.StringIO()):
            for group in (["Upper Farm", "Minors AAA"], ["Minors AA", "Majors"]):
                with self.subTest(group=group), self.assertRaises(ModelBuilt):
                    pulpFall.solve_combined(group, self.calendar.copy(), self.teams)


class SheetsTests(unittest.TestCase):
    def test_real_worksheet_serializes_publish_without_network(self):
        client = Mock(spec=HTTPClient)
        sheet = gspread.Worksheet(None, {"sheetId": 0, "title": "Schedule",
                                        "gridProperties": {"rowCount": 10, "columnCount": 10}},
                                  spreadsheet_id="test-sheet", client=client)
        frame = pd.DataFrame({"Team": ["A"], "Games": [9]})
        with patch.object(gsheets, "_ensure_worksheet", return_value=sheet):
            gsheets.publish_df_to_gsheet(frame, spreadsheet_key="test-sheet",
                                         cooldown_seconds=0, row_names=False, clean=True)
        args, kwargs = client.values_update.call_args
        self.assertEqual(args, ("test-sheet", "'Schedule'!A1"))
        self.assertEqual(kwargs["body"]["values"], [["Team", "Games"], ["A", "9"]])
        client.batch_update.assert_called_once()


if __name__ == "__main__":
    unittest.main()
