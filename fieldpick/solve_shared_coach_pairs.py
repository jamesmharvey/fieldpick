"""Coach04 fix + Coach05 (Seniors side), via two targeted re-solves on top of the current
schedule (LF_01 morning-split already applied surgically by apply_lower_farm_split.py):

  1. Minors AA re-solve -- AA_04 pinned off mid-day (11:00/11:30) so a Seniors slot is
     free for Seniors_03; all prior AA pins (AA_07 dates, AA_12/AA_08 cascade, AA_05
     Coach17) still hold. Everything outside AA stays fixed.
  2. Jr/Sr re-solve -- Seniors_04 pinned to 12:00 on the odd weeks (so Coach05 is clear
     while LF_01 is in the morning); Coach04 (AA_04/Seniors_03) stays HARD so Seniors_03
     avoids the now-off-mid-day AA_04; Coach15+Coach05 relaxed so the accepted split overlaps
     don't make the model infeasible.

Run from repo root: python fieldpick/solve_shared_coach_pairs.py   (writes data/calendar.pkl)
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame, clear_division  # noqa: E402
import pulpFall  # noqa: E402

cFrame = load_frame("data/calendar.pkl")
tFrame = load_frame("data/teams.pkl")

# Clear Jr/Sr BEFORE the AA solve: otherwise the Coach04 pair (AA_04/Seniors_03) fires
# against Seniors_03's OLD position and, with the AA_04 off-mid-day pins, is infeasible.
# With Seniors unscheduled the pair goes dormant; AA_04 is placed by its pins, then the
# Jr/Sr solve re-places Seniors_03 to avoid the now-fixed AA_04.
clear_division(cFrame, "Minors AA")
clear_division(cFrame, "Juniors")
clear_division(cFrame, "Seniors")
cFrame = pulpFall.solve_combined(["Minors AA"], cFrame, tFrame)
print("Minors AA re-solved (AA_04 off mid-day) ->", flush=True)

cFrame = pulpFall.solve_jr_sr(cFrame, tFrame)
print("Jr/Sr re-solved (Seniors_04 -> 12 odd weeks; Seniors_03 avoids AA_04) ->", flush=True)

save_frame(cFrame, "calendar.pkl")
print("saved -> data/calendar.pkl (next: checks.py)")
