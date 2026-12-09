"""Give AAA_05 field variety (had 5x Parkside 14:00 -- Coach02/Coach06 box them out of
mornings, and LF_08 at 11-2 usually blocks noon too). Three matchup swaps, no cascade:

  wk4 10/04: AAA Parkside 14:00 (AAA_06 v AAA_05) <-> Rossi 12:00 (AAA_02 v AAA_11).
             LF_08 is already 8-11 that week so noon is open for AAA_05; AAA_02 lands
             14:00 which is clear of UF_06 (Coach11, 8-11).
  wk2 09/20: first move LF_08's game (LF_08 v LF_03, 11-2 Fort Scott) <-> the 8-11
             Fort Scott game (LF_10 v LF_04) to open the noon window for AAA_05
             (partner is not LF_01, whose Coach15/Coach05 alternation is pinned);
             then AAA Parkside 14:00 (AAA_03 v AAA_05) <-> Rossi 12:00 (AAA_12 v AAA_07).

Net: AAA_05 Parkside 5->3, Rossi 1->3; AAA_07 gets its first Parkside (5x Rossi before);
AAA_03 trades its only Parkside for a 3rd Rossi (accepted). Matchup swaps preserve
opponents + home/away, so round-robin, H/A, and Tepper balance are untouched.
Dry-run default; --apply writes data/calendar.pkl. Run checks.py + verify_pins.py after.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")

# (date, matchup A teams, matchup B teams) -- swap the two rows' matchups
SWAPS = [
    ("2026-10-04", {"AAA_06", "AAA_05"}, {"AAA_02", "AAA_11"}),
    ("2026-09-20", {"LowerFarm_08", "LowerFarm_03"}, {"LowerFarm_10", "LowerFarm_04"}),
    ("2026-09-20", {"AAA_03", "AAA_05"}, {"AAA_12", "AAA_07"}),
]


def _row(c, date, teams):
    m = (c["Date"].astype(str).str.startswith(date)
         & c.apply(lambda r: {r["Home_Team"], r["Away_Team"]} == teams, axis=1))
    idx = c.index[m]
    assert len(idx) == 1, f"{date} {teams}: matched {len(idx)} rows"
    return idx[0]


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    for date, ta, tb in SWAPS:
        a, b = _row(c, date, ta), _row(c, date, tb)
        for col in SWAP_COLS:
            c.at[a, col], c.at[b, col] = c.at[b, col], c.at[a, col]
        print(f"  {date}: {sorted(ta)} -> {c.at[b,'Start']} {c.at[b,'Full_Field'][:20]:20} | "
              f"{sorted(tb)} -> {c.at[a,'Start']} {c.at[a,'Full_Field'][:20]}")
    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl")
    else:
        print("\n(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
