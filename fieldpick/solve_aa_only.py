"""Targeted re-solve of ONLY the Minors AA division, keeping every other division
fixed at its current assignment. Used to grant AA_07's 11/1 9:00 request: the AA
requirements are pinned (AA_07 10/18 morning + 11/1 9:00, AA_12->9:00 & AA_08->11:00
on 10/11 to preserve the AAA_02 cascade's AA side, AA_05->14:00 9/27 Coach17) and
CBC re-derives coach-valid opponents for the rest of AA. AA's cross-division coach
conflicts (vs Majors/TeeBall) are honored via forbid_overlap against the fixed schedule.

Run from repo root: python fieldpick/solve_aa_only.py   (writes data/calendar.pkl)
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame, clear_division  # noqa: E402
import pulpFall  # noqa: E402

cFrame = load_frame("data/calendar.pkl")   # current schedule (7/8 delivered, AAA cascade in place)
tFrame = load_frame("data/teams.pkl")
clear_division(cFrame, "Minors AA")        # so AA teams aren't treated as already-scheduled
cFrame = pulpFall.solve_combined(["Minors AA"], cFrame, tFrame)
save_frame(cFrame, "calendar.pkl")
print("Minors AA re-solved with everything else fixed -> data/calendar.pkl (next: checks.py)")
