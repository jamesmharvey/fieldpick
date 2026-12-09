"""Coach05 split, LF side: move LowerFarm_01 to a MORNING slot on the 5 ODD weeks only
(matchup swaps), so it overlaps TeeBall_09 (Coach15, assistant) those weeks. The 4 EVEN
weeks are left untouched -- LF_01 keeps its 11-14 same-field back-to-back with TeeBall_09
(the Coach15 walk-over), and Coach05's LF_01/Seniors_04 overlap lands on those even weeks
instead (Seniors_04 is pinned to 12:00 on the odd weeks by the Jr/Sr re-solve so Coach05 is
clear there). Each swap trades LF_01's whole matchup with a non-LF_08 morning matchup
(LF_08 carries Coach02's relaxed AAA_05 conflict, so we don't drag it). Opponents + home/
away are preserved (matchup swap); only the time-of-day changes.

Dry-run default; --apply writes data/calendar.pkl. Run checks.py after.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")

# (date, LF_01's current 11-14 matchup, the morning matchup to trade it with)
SWAPS = [
    ("2026-09-13", {"LowerFarm_08", "LowerFarm_01"}, {"LowerFarm_06", "LowerFarm_09"}),
    ("2026-09-27", {"LowerFarm_01", "LowerFarm_06"}, {"LowerFarm_03", "LowerFarm_09"}),
    ("2026-10-11", {"LowerFarm_01", "LowerFarm_03"}, {"LowerFarm_05", "LowerFarm_09"}),
    ("2026-10-25", {"LowerFarm_05", "LowerFarm_01"}, {"LowerFarm_04", "LowerFarm_07"}),
    ("2026-11-08", {"LowerFarm_09", "LowerFarm_01"}, {"LowerFarm_04", "LowerFarm_02"}),
]


def _row(c, date, teams):
    m = (c["Date"].astype(str).str.startswith(date)
         & c.apply(lambda r: {r["Home_Team"], r["Away_Team"]} == teams, axis=1))
    idx = c.index[m]
    assert len(idx) == 1, f"{date} {teams}: matched {len(idx)} rows"
    return idx[0]


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    for date, lf01_teams, morning_teams in SWAPS:
        a = _row(c, date, lf01_teams)      # LF_01 at 11-14
        b = _row(c, date, morning_teams)   # morning target
        assert c.at[a, "Start"] == "11:00", f"{date} LF_01 slot start={c.at[a,'Start']}"
        assert c.at[b, "Start"] in ("08:00", "09:00"), f"{date} morning start={c.at[b,'Start']}"
        for col in SWAP_COLS:
            c.at[a, col], c.at[b, col] = c.at[b, col], c.at[a, col]
        print(f"  {date}: LF_01 -> {c.at[b,'Start']} {c.at[b,'Full_Field'][:20]:20} "
              f"(Coach15 overlap); {morning_teams} -> 11:00 {c.at[a,'Full_Field'][:20]}")
    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl")
    else:
        print("\n(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
