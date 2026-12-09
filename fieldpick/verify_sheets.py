"""Read the LIVE Google Sheet back and verify every tab matches data/calendar.pkl.
Written after a coach found "Sunset Rec" in a home-team cell (flagged as Full Schedule
row 219 col H; on division tabs col H IS Home_Team_Name) -- the pickle was clean, so the
artifact was sheet-side; this script proves the published state is right after any publish.

Checks:
  - Full Schedule: row count == pickle rows; Home/Away_Team columns match the pickle
    row-for-row; prints sheet row 219 for eyeball comparison.
  - Each division tab: game count matches pickle; every Home/Away_Team_Name cell is a
    valid team code (fall publishes numbered teams); no field/location string (e.g.
    "Sunset Rec") appears in a team column anywhere.
Read-only; exits 1 on any mismatch.
"""
import re
import sys

sys.path.insert(0, "fieldpick")
import gspread  # noqa: E402
import pandas as pd  # noqa: E402
from inputs import spreadsheet_key  # noqa: E402

TEAM_PAT = re.compile(r"^(TeeBall|LowerFarm|UpperFarm|Rookie|AAA|AA|Majors|Juniors|Seniors)_\d\d$")
DIV_TABS = ["Tee Ball", "Lower Farm", "Upper Farm", "Rookie", "Minors AAA", "Minors AA",
            "Majors", "Juniors", "Seniors"]

c = pd.read_pickle("data/calendar.pkl")
from gsheets import _get_spreadsheet
sh = _get_spreadsheet(spreadsheet_key)
bad = 0

# ---- Full Schedule ----
ws = sh.worksheet("Full Schedule")
vals = ws.get_all_values()
hdr, rows = vals[0], vals[1:]
col = {name: i for i, name in enumerate(hdr)}
print(f"Full Schedule: {len(rows)} data rows (pickle {len(c)})", end="")
if len(rows) != len(c):
    print("  MISMATCH"); bad += 1
else:
    print("  ok")
mism = 0
for i, (_, pr) in enumerate(c.iterrows()):
    for pcol in ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name", "Full_Field", "Start"):
        want = "" if pd.isna(pr[pcol]) else str(pr[pcol])
        got = rows[i][col[pcol]] if i < len(rows) else "<missing>"
        if want != got:
            if mism < 5:
                print(f"  MISMATCH sheet row {i+2} {pcol}: sheet={got!r} pickle={want!r}")
            mism += 1
print(f"  cell comparison (team/field/start cols): {mism} mismatches")
bad += mism
r219 = rows[217] if len(rows) > 217 else None
if r219:
    print(f"  sheet row 219: {r219[col['Date']][:10]} {r219[col['Start']]} {r219[col['Full_Field']]}"
          f" | home={r219[col['Home_Team_Name']]!r} away={r219[col['Away_Team_Name']]!r}")

# ---- division tabs ----
for tab in DIV_TABS:
    ws = sh.worksheet(tab)
    vals = ws.get_all_values()
    hdr, rows = vals[0], vals[1:]
    col = {name: i for i, name in enumerate(hdr)}
    want_n = int((c["Division"] == tab).sum())
    n_bad = 0
    for i, r in enumerate(rows):
        for tc in ("Home_Team_Name", "Away_Team_Name"):
            v = r[col[tc]]
            if not TEAM_PAT.match(v):
                print(f"  {tab} sheet row {i+2}: bad {tc} = {v!r}")
                n_bad += 1
    status = "ok" if (len(rows) == want_n and n_bad == 0) else "PROBLEM"
    print(f"{tab}: {len(rows)} rows (pickle {want_n}), bad team cells: {n_bad}  {status}")
    bad += n_bad + (0 if len(rows) == want_n else 1)

print(f"\n{'ALL SHEETS VERIFIED CLEAN' if bad == 0 else f'{bad} PROBLEMS FOUND'}")
sys.exit(1 if bad else 0)
