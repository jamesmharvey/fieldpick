"""Rebalance Tepper home/away for the three teams stuck at 0 home / 2 away
(AAA_04, AAA_09, Majors_01) by flipping home/away designations only -- NO timeslot,
field, or opponent changes. Each flip swaps who is home in one existing game.

AAA_09 and Majors_01 are overall away-heavy, so a Tepper away->home flip also improves
their overall split. AAA_04 (and Majors_07, which donates the Tepper home to Majors_01)
are overall home-heavy/away-heavy respectively, so each gets a compensating NON-Tepper
flip to stay at a 5/4 or 4/5 overall split. Net: all three fixed to Tepper 1/1, every
touched team stays 5/4 or 4/5 overall, and no team is pushed to a new 0/2 or 2/0 Tepper.

Each entry is (date, current_home, current_away): after the flip current_away is home.
Dry-run default; --apply writes data/calendar.pkl. Run checks.py after.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

FLIPS = [
    ("2026-10-11", "AAA_02", "AAA_09"),      # Tepper 8:30: give AAA_09 a home Tepper
    ("2026-10-25", "AAA_01", "AAA_04"),      # Tepper 8:30: give AAA_04 a home Tepper
    ("2026-09-13", "AAA_04", "AAA_10"),      # non-Tepper: compensate AAA_04 back to 5/4
    ("2026-10-11", "Majors_07", "Majors_01"),  # Tepper 14:30: give Majors_01 a home Tepper
    ("2026-09-13", "Majors_05", "Majors_07"),  # non-Tepper: compensate Majors_07 back to 4/5
]


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    for date, home, away in FLIPS:
        m = (c["Date"].astype(str).str.startswith(date)
             & (((c["Home_Team"] == home) & (c["Away_Team"] == away))))
        idx = c.index[m]
        assert len(idx) == 1, f"flip {date} {home}v{away}: matched {len(idx)} rows"
        i = idx[0]
        c.at[i, "Home_Team"], c.at[i, "Away_Team"] = away, home
        c.at[i, "Home_Team_Name"], c.at[i, "Away_Team_Name"] = c.at[i, "Away_Team_Name"], c.at[i, "Home_Team_Name"]
        tep = "Tepper" if "Tepper" in str(c.at[i, "Full_Field"]) else "     "
        print(f"  {date} {c.at[i,'Start']} [{tep}] {home}(H->A)  {away}(A->H)")
    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl (next: checks.py)")
    else:
        print("\n(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
