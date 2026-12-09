"""Apply SF RPD field-availability changes to the SOLVED calendar in place, with
no re-solve -- so the hand-tweaks (afternoon / Tepper date-swap / Majors_09 early
game) are all preserved.

SF RPD updated the fall Sunday field matrix (Google Sheet "SFLL Fall Ball 2026_
Fields-Schedule Matrix" -> tab "Sunday Schedule", pulled 2026-08-29). Diff vs the
prior matrix is exactly 2 slot moves (slots/division unchanged):

  1. Minors AA 14:00 : Aptos - Field 1  ->  Sunset Rec - Diamond   (field change; same 14:00, both region SF)
  2. Upper Farm       : Aptos - Field 1 11:00  ->  Aptos - Field 1 12:00   (1h later; same field)

Both destination slots were unused and both regions are SF, so relocating the
assigned games is conflict-clean (no double-booking, no new cross-region travel).
Each move rewrites every matching row across all 9 Sundays (assigned or not).

Dry-run by default; --apply writes data/calendar.pkl. Then: checks.py, then publish.
Usage: python fieldpick/apply_field_moves.py [--apply]
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

# each move: match (Intended_Division, Full_Field, Start) -> set these columns
MOVES = [
    {"match": ("Minors AA", "Aptos - Field 1", "14:00"),
     "set": {"Location": "Sunset Rec", "Field": "Diamond", "Full_Field": "Sunset Rec - Diamond"},
     "label": "Minors AA 14:00: Aptos -> Sunset Rec"},
    {"match": ("Upper Farm", "Aptos - Field 1", "11:00"),
     "set": {"Start": "12:00", "End": "15:00"},
     "label": "Upper Farm Aptos: 11:00 -> 12:00"},
]

# The Upper Farm 11:00->12:00 shift makes UpperFarm_04's Aptos slot overlap AA_06
# (both Coach10; AA_06 was also forced off Aptos to Sunset Rec 14:00). Move
# UpperFarm_04's matchup to an 11:00 slot so it's back-to-back (not overlapping)
# with AA_06, by swapping the Aptos-12:00 matchup with a NON-shared-coach 11:00
# Upper Farm matchup on the two affected Sundays. Same-day matchup swap: opponents
# and home/away are preserved; only field/time change. (Parkside 11:00 on both
# dates holds a conflict-free Upper Farm game.)
SWAPS = [
    {"date": "2026-09-27", "a": ("Aptos - Field 1", "12:00"), "b": ("Parkside - Field 1", "11:00")},
    {"date": "2026-11-01", "a": ("Aptos - Field 1", "12:00"), "b": ("Parkside - Field 1", "11:00")},
]
SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")


def run(path="data/calendar.pkl", apply=False):
    c = load_frame(path)
    for mv in MOVES:
        div, fld, start = mv["match"]
        mask = (c["Intended_Division"] == div) & (c["Full_Field"] == fld) & (c["Start"] == start)
        n = int(mask.sum())
        filled = int((mask & c["Home_Team"].notna() & (c["Home_Team"] != "")).sum())
        print(f"{mv['label']}: {n} slot-rows ({filled} with a game)")
        for _, r in c[mask & c["Home_Team"].notna() & (c["Home_Team"] != "")].sort_values("Date").iterrows():
            print(f"    {str(r['Date'])[:10]}  {r['Home_Team']} v {r['Away_Team']}")
        for col, val in mv["set"].items():
            c.loc[mask, col] = val

    for sw in SWAPS:
        am = c["Date"].astype(str).str.startswith(sw["date"]) & (c["Full_Field"] == sw["a"][0]) & (c["Start"] == sw["a"][1])
        bm = c["Date"].astype(str).str.startswith(sw["date"]) & (c["Full_Field"] == sw["b"][0]) & (c["Start"] == sw["b"][1])
        ai, bi = c.index[am], c.index[bm]
        assert len(ai) == 1 and len(bi) == 1, f"swap {sw} matched {len(ai)}/{len(bi)} rows"
        ai, bi = ai[0], bi[0]
        print(f"de-conflict swap {sw['date']}: {sw['a'][1]}@{sw['a'][0]} ({c.at[ai,'Home_Team']}v{c.at[ai,'Away_Team']}) "
              f"<-> {sw['b'][1]}@{sw['b'][0]} ({c.at[bi,'Home_Team']}v{c.at[bi,'Away_Team']})")
        for col in SWAP_COLS:
            c.at[ai, col], c.at[bi, col] = c.at[bi, col], c.at[ai, col]

    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl  (next: python fieldpick/checks.py, then publish)")
    else:
        print("\n(dry run; rerun with --apply to write data/calendar.pkl)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
