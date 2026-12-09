"""Release regressions for edited schedules, local saves and PDF output."""
import contextlib
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'fieldpick'))
from validation import opponent_problems, field_problems
from frametools import save_frame, assign_row
from inputs import division_info, team_names
from helpers import sports_connect_division_names
import gsheets


class ReleaseTests(unittest.TestCase):
    def test_failed_pipeline_never_replaces_current_calendar(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            shutil.copy2(ROOT/'run.sh', root/'run.sh')
            (root/'.venv/bin').mkdir(parents=True)
            (root/'.venv/bin/python').symlink_to(sys.executable)
            (root/'data').mkdir()
            current = root/'data/calendar.pkl'
            current.write_bytes(b'previous schedule must survive')
            pipeline = root/'test_pipeline.sh'
            pipeline.write_text('#!/bin/bash\nexit 1\n')
            pipeline.chmod(0o755)
            result = subprocess.run(['bash', 'run.sh'], cwd=td, capture_output=True,
                                    env={**os.environ, 'CAFFEINATED':'1'})
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(current.read_bytes(), b'previous schedule must survive')

    def test_repeated_only_opponents_rejected(self):
        games = pd.DataFrame([{'Home_Team': f'T{i}', 'Away_Team': f'T{i+1}'}
                              for _ in range(9) for i in range(0, 10, 2)])
        self.assertTrue(opponent_problems(games, 10, 9))

    def test_valid_round_robin_and_juniors_repeats(self):
        games = pd.DataFrame([{'Home_Team': f'T{i}', 'Away_Team': f'T{j}'}
                              for i in range(4) for j in range(i+1, 4)])
        self.assertEqual(opponent_problems(games, 4, 3), [])
        self.assertEqual(opponent_problems(pd.concat([games]*3), 4, 9), [])
        # A 12-team division playing nine games need not meet every opponent.
        self.assertEqual(opponent_problems(games, 12, 9), [])

    def test_field_overlap_and_adjacent_boundaries(self):
        games = pd.DataFrame([dict(Date='2026-09-13', Full_Field='Example', Start=a, End=b)
                              for a,b in [('09:00','11:00'),('10:30','12:30')]])
        self.assertTrue(field_problems(games))
        games.loc[1, 'Start'] = '11:00'
        self.assertEqual(field_problems(games), [])
        games.loc[1, 'Start'] = '12:30'
        self.assertTrue(field_problems(games))

    def test_atomic_save_preserves_prior_state_and_failed_write(self):
        with tempfile.TemporaryDirectory() as td, contextlib.chdir(td):
            old, new = pd.DataFrame({'x':[1]}), pd.DataFrame({'x':[2]})
            save_frame(old, 'calendar.pkl')
            with patch.object(pd.DataFrame, 'to_pickle', side_effect=OSError('disk full')):
                with self.assertRaises(OSError): save_frame(new, 'calendar.pkl')
            pd.testing.assert_frame_equal(pd.read_pickle('data/calendar.pkl'), old)
            save_frame(new, 'calendar.pkl')
            pd.testing.assert_frame_equal(pd.read_pickle('data/calendar.pkl'), new)
            for backup in Path('backups').iterdir():
                pd.testing.assert_frame_equal(pd.read_pickle(backup), old)

    def test_unconfigured_sheet_never_loads_credentials(self):
        with patch.object(gsheets, '_get_credentials') as credentials:
            with self.assertRaisesRegex(ValueError, 'FIELDPICK_SPREADSHEET_ID'):
                gsheets._get_spreadsheet('')
            credentials.assert_not_called()

    def test_team_mappings_and_actual_pdf_template(self):
        for division, info in division_info.items():
            expected = {f'{sports_connect_division_names[division]}_{i+1:02d}'
                        for i in range(info['teams'])}
            self.assertEqual(expected, set(team_names[division]))
        with tempfile.TemporaryDirectory() as td:
            scratch = Path(td)
            subprocess.run([sys.executable, str(ROOT/'fieldpick/create-calendar.py')],
                           cwd=td, check=True, capture_output=True)
            calendar = pd.read_pickle(scratch/'data/calendar.pkl')
            slot = calendar[calendar.Intended_Division == 'Tee Ball'].index[0]
            assign_row(calendar, slot, 'Tee Ball', 'TeeBall_01', 'TeeBall_02', safe=False)
            calendar.to_pickle(scratch/'data/calendar.pkl')
            (scratch/'fieldpick').symlink_to(ROOT/'fieldpick', target_is_directory=True)
            result = subprocess.run([sys.executable, str(ROOT/'fieldpick/print.py')],
                                    cwd=td, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(list(scratch.rglob('*.pdf'))), 3)
