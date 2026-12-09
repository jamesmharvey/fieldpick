"""HYPOTHETICAL (not published): swap the Lower Farm and Rookie slots at Laurel Hill so
LF gets the 14:00-17:00 slot, then re-solve LF + Jr/Sr for a conflict-free
Seniors/LowerFarm/TeeBall cascade. Writes data/calendar_laurelhill_hypo.pkl ONLY --
data/calendar.pkl (the published schedule) is never modified.

The construction (hypothetical slot arrangement):
  - Laurel Hill becomes TB 9-11 / Rookie 11-2 / LF 14-17. The existing Rookie matchups
    move to 11-2 unchanged (no Rookie re-solve; Rookie_08 at 11:00 only touches TB_08).
  - LowerFarm_01 pinned into the LH 14-17 slot all 9 weeks: clears TeeBall_09 (Coach15)
    every week, and clears Seniors_04 (Coach05) provided Sr_04 plays at 9:00 -- so Sr_04
    is pinned to 09:00 all 9 weeks and the Coach15/Coach05 pairs go back to HARD conflicts.
  - B2B_SAME_FIELD (the Coach15 TB->LF walk-over) is dropped: it hard-ties LF_01 to
    TB_09's field, which contradicts LF_01-at-Laurel-Hill-weekly.
  - EXEMPT_FUDGE raised so LF_01's 9x Laurel Hill passes the per-field cap (it is a
    deliberate pin); all other teams keep normal caps.
  - AA / Majors / AAA / UF / Rookie / TB schedules stay EXACTLY as published; the Jr/Sr
    solve avoids the fixed AA_04 (Coach04) as usual.

Run from repo root:
  FALL_P1_LIMIT=300 FALL_P2_LIMIT=120 FALL_QUIET=1 python fieldpick/hypo_laurelhill.py
Then validate with: python fieldpick/hypo_verify.py
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame, clear_division  # noqa: E402
import inputs  # noqa: E402

# ---- 1. mutate the season config IN PLACE, before pulpFall imports it ----
inputs.PINS[:] = [p for p in inputs.PINS
                  if not (p["team"] == "Seniors_04" and p.get("start") == "12:00")]
DATES = ["2026-09-13", "2026-09-20", "2026-09-27", "2026-10-04", "2026-10-11",
         "2026-10-18", "2026-10-25", "2026-11-01", "2026-11-08"]
inputs.PINS.append({"team": "LowerFarm_01", "field": "Laurel Hill", "op": "==", "n": 9,
                    "why": "HYPO: LF_01 lives in the LH 14:00 slot (clears TB_09 + Sr_04)"})
for d in DATES:
    inputs.PINS.append({"team": "Seniors_04", "date": d, "start": "09:00", "op": "==", "n": 1,
                        "why": f"HYPO: Sr_04 -> 9:00 {d} (Coach05 clear of LF_01 14:00)"})
inputs.RELAX_CONFLICTS[:] = [p for p in inputs.RELAX_CONFLICTS
                             if "LowerFarm_01" not in p]   # Coach15 + Coach05 back to HARD
inputs.B2B_SAME_FIELD.clear()                              # walk-over rule contradicts the pin

# The Coach07/Coach04/Coach05 squeeze (proved by bisection): on a week where Majors_09
# forces Juniors_03 to 9:00 (noon game, or the 14:30 Tepper that clips the Jr noon slot
# by 30 min) AND AA_04's 14:00 game forces Seniors_03 to 9:00, the only outlet is a
# Sr_03-v-Sr_04 head-to-head at 9:00 -- and only 3 exist. Weeks {2,5,7,9} all demand one.
# Fix: pin AA_04 to 9:00 on weeks 3,4 (where it already sits) AND week 7, so the
# head-to-heads land exactly on {2,5,9}. Week 7 can't be done surgically (every swap hits
# a repeat-opponent or Coach08), hence the Minors AA re-solve below.
for d in ("2026-09-27", "2026-10-04", "2026-10-25"):
    inputs.PINS.append({"team": "AA_04", "date": d, "start": "09:00", "op": "==", "n": 1,
                        "why": f"HYPO: AA_04 -> 9:00 {d} (frees Sr_03 to noon; h2h budget = {{2,5,9}})"})

# Coach02 (AAA_05/LowerFarm_08) stays RELAXED for the accepted week-1 Tepper overlap, so the
# LF re-solve doesn't know to keep LF_08 clear of AAA_05 the other 8 weeks (the published
# schedule was clean there only by inheritance -- the first hypo run put LF_08 over AAA_05
# on wk8). Pin LF_08 out of AAA_05's fixed windows: AAA_05 plays 12-3 on wks 2,3,4,8 (LF_08
# must be morning -- the 11-2 slot overlaps 12-2) and 11-2 on wk9 (LF_08 must be 8-11).
# AAA_05's 14:00 weeks (5,6,7) can't overlap any LF slot, and wk1 is the accepted overlap.
for d in ("2026-09-20", "2026-09-27", "2026-10-04", "2026-11-01"):
    inputs.PINS.append({"team": "LowerFarm_08", "date": d, "start": "11:00", "op": "==", "n": 0,
                        "why": f"HYPO: LF_08 morning {d} (clear of AAA_05 noon; Coach02)"})
inputs.PINS.append({"team": "LowerFarm_08", "date": "2026-11-08", "start": "08:00", "op": "==", "n": 1,
                    "why": "HYPO: LF_08 -> 8:00 11/8 (clear of AAA_05 11-2; Coach02)"})
# ...and LF_08 must not be LF_01's VISITOR at Laurel Hill 14-17 except on wk1 (accepted
# AAA_05 overlap week) or wk9 (AAA_05 at 11-2, clear): 14-17 overlaps AAA_05's noon games
# (wks 2,3,4,8) and its 14:00 games (wks 5,6,7). LF is a complete round robin, so
# LF_08-v-LF_01 is forced into wk1 or wk9 by keeping LF_08 off 14:00 on wks 2-8.
for d in ("2026-09-20", "2026-09-27", "2026-10-04", "2026-10-11", "2026-10-18",
          "2026-10-25", "2026-11-01"):
    inputs.PINS.append({"team": "LowerFarm_08", "date": d, "start": "14:00", "op": "==", "n": 0,
                        "why": f"HYPO: LF_08 not at LH 14:00 {d} (would overlap AAA_05; Coach02)"})

import pulpFall  # noqa: E402  (must import AFTER the mutations above)
pulpFall.EXEMPT_FUDGE = 99                                 # allow LF_01's 9x Laurel Hill

assert ("LowerFarm_01", "TeeBall_09") in pulpFall.ACTIVE_CONFLICTS
assert ("LowerFarm_01", "Seniors_04") in pulpFall.ACTIVE_CONFLICTS

# ---- 2. swap the Laurel Hill LF/Rookie slot ownership (matchups ride along) ----
cFrame = load_frame("data/calendar.pkl")
tFrame = load_frame("data/teams.pkl")
PAYLOAD = ("Intended_Division", "Division", "Home_Team", "Home_Team_Name",
           "Away_Team", "Away_Team_Name", "Game_ID")
lh = cFrame["Full_Field"].astype(str).str.contains("Laurel Hill", na=False)
for wk in sorted(cFrame.loc[lh, "Week_Name"].unique()):
    wkm = lh & (cFrame["Week_Name"] == wk)
    li = cFrame.index[wkm & (cFrame["Start"] == "11:00")]
    ri = cFrame.index[wkm & (cFrame["Start"] == "14:00")]
    assert len(li) == 1 and len(ri) == 1, f"{wk}: LH slots {len(li)}/{len(ri)}"
    li, ri = li[0], ri[0]
    assert cFrame.at[li, "Intended_Division"] == "Lower Farm"
    assert cFrame.at[ri, "Intended_Division"] == "Rookie"
    for col in PAYLOAD:   # Rookie matchup -> 11:00 row; LF matchup -> 14:00 row (cleared below)
        cFrame.at[li, col], cFrame.at[ri, col] = cFrame.at[ri, col], cFrame.at[li, col]
print("Laurel Hill: 9 weeks re-slotted -> TB 9-11 / Rookie 11-2 / LF 14-17")

# ---- 3. re-solve LF, then Jr/Sr, everything else fixed ----
# HYPO_SKIP_LF=1 resumes from the saved post-LF frame (fast Jr/Sr iteration).
import os  # noqa: E402
if os.environ.get("HYPO_SKIP_LF"):
    cFrame = load_frame("data/calendar_laurelhill_hypo_lf.pkl")
    print("resuming from post-AA+LF intermediate")
else:
    clear_division(cFrame, "Lower Farm")
    clear_division(cFrame, "Juniors")
    clear_division(cFrame, "Seniors")
    clear_division(cFrame, "Minors AA")
    pulpFall.EXEMPT_FUDGE = 3            # normal caps for the AA re-solve
    cFrame = pulpFall.solve_combined(["Minors AA"], cFrame, tFrame)
    print("Minors AA re-solved (AA_04 -> 9:00 on wks 3,4,7)")
    pulpFall.EXEMPT_FUDGE = 99           # only the LF solve needs the loose cap (LF_01 9x LH)
    cFrame = pulpFall.solve_combined(["Lower Farm"], cFrame, tFrame)
    pulpFall.EXEMPT_FUDGE = 3
    save_frame(cFrame, "calendar_laurelhill_hypo_lf.pkl")
    print("Lower Farm re-solved (LF_01 -> Laurel Hill 14:00 x9); intermediate saved")
cFrame = pulpFall.solve_jr_sr(cFrame, tFrame)
print("Jr/Sr re-solved (Sr_04 -> 9:00 x9)")

# ---- 4. Jr->D2 / Sr->F1 field preference, then names = codes ----
js = cFrame["Intended_Division"].astype(str).str.contains("Juniors/Seniors", na=False)
for (wk, st), grp in cFrame[js].groupby(["Week_Name", "Start"]):
    if len(grp) != 2:
        continue
    i, j = grp.index
    divs = {k: ("Jr" if str(cFrame.at[k, "Home_Team"]).startswith("Juniors") else "Sr") for k in (i, j)}
    flds = {k: ("F1" if "Field 1" in cFrame.at[k, "Full_Field"] else "D2") for k in (i, j)}
    if {(divs[i], flds[i]), (divs[j], flds[j])} == {("Jr", "F1"), ("Sr", "D2")}:
        for col in ("Full_Field", "Location", "Field"):
            cFrame.at[i, col], cFrame.at[j, col] = cFrame.at[j, col], cFrame.at[i, col]
for side in ("Home", "Away"):
    cFrame[side + "_Team_Name"] = cFrame[side + "_Team"]

save_frame(cFrame, "calendar_laurelhill_hypo.pkl")
print("saved -> data/calendar_laurelhill_hypo.pkl  (published calendar.pkl untouched)")
