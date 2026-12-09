"""Deliver ALL the league requests SURGICALLY on the clean baseline — no re-solve
(CBC can't solve the pinned combined groups). Validated instantly by checks.py.

Two primitives:
  MATCHUP_SWAPS  swap two slots' whole matchups on a date (opponents + home/away preserved)
  TEAM_SWAPS     swap two TEAMS' positions between their slots on a date (changes opponents;
                 used to keep a coach-conflicted team OUT of a slot the cascade would drag it into)

Requests:
  1. AA_07 -> 9:00 on 10/18            (matchup swap; conflict-free)
  2. AAA_05 -> 8:30 Tepper on 9/13     (matchup swap; accepts AAA_05's coach overlaps)
  3. AAA_02 -> 8:30 Tepper on 10/11    (a cascade: 6 matchup swaps) + AA_06<->AA_04 team swap
     so AA_12 plays AA_04 (new) at 9:00 instead of dragging AA_06 (Coach10) into the morning.

Dry-run by default; --apply writes data/calendar.pkl. Always run checks.py after.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")

MATCHUP_SWAPS = [
    {"label": "AA_07 -> 09:00 on 10/18", "date": "2026-10-18",
     "a": ("Sunset Rec - Diamond", "14:00"), "b": ("Potrero - D2", "09:00")},
    {"label": "AAA_05 -> 08:30 Tepper on 9/13", "date": "2026-09-13",
     "a": ("Parkside - Field 1", "14:00"), "b": ("Tepper - Field 1", "08:30")},
    # --- AAA_02 cascade (10/11) ---
    {"label": "AAA_02 -> 8:30 Tepper 10/11", "date": "2026-10-11",
     "a": ("Rossi - Field 2", "12:00"), "b": ("Tepper - Field 1", "08:30")},
    {"label": "UF_06 -> 12:00 Aptos 10/11", "date": "2026-10-11",
     "a": ("Fort Scott - North Diamond", "08:00"), "b": ("Aptos - Field 1", "12:00")},
    {"label": "AA_12 -> 9:00 Potrero 10/11", "date": "2026-10-11",
     "a": ("Sunset Rec - Diamond", "14:00"), "b": ("Potrero - D2", "09:00")},
    {"label": "Majors_01 -> 14:30 Tepper 10/11", "date": "2026-10-11",
     "a": ("Balboa - D1", "09:00"), "b": ("Tepper - Field 1", "14:30")},
    {"label": "AA_08 -> 11:00 Balboa 10/11", "date": "2026-10-11",
     "a": ("Junipero Serra - Field 1", "14:00"), "b": ("Balboa - D2", "11:00")},
]

# (date, teamA, teamB): swap where teamA and teamB sit that day, keeping each one's OPPONENT.
TEAM_SWAPS = [
    ("2026-10-11", "AA_06", "AA_04"),   # AA_12 ends up vs AA_04 (new) at 9:00; AA_06 stays afternoon (clears Coach10)
]


def slot_mask(c, date, field, start):
    return (c["Date"].astype(str).str.startswith(date) & (c["Full_Field"] == field) & (c["Start"] == start))


def do_matchup_swaps(c):
    for sw in MATCHUP_SWAPS:
        ai = c.index[slot_mask(c, sw["date"], *sw["a"])]
        bi = c.index[slot_mask(c, sw["date"], *sw["b"])]
        assert len(ai) == 1 and len(bi) == 1, f"{sw['label']}: matched {len(ai)}/{len(bi)}"
        ai, bi = ai[0], bi[0]
        print(f"  {sw['label']}: {c.at[ai,'Home_Team']}v{c.at[ai,'Away_Team']} <-> {c.at[bi,'Home_Team']}v{c.at[bi,'Away_Team']}")
        for col in SWAP_COLS:
            c.at[ai, col], c.at[bi, col] = c.at[bi, col], c.at[ai, col]


def do_team_swaps(c):
    for date, ta, tb in TEAM_SWAPS:
        d = c["Date"].astype(str).str.startswith(date)
        ia = c.index[d & ((c["Home_Team"] == ta) | (c["Away_Team"] == ta))]
        ib = c.index[d & ((c["Home_Team"] == tb) | (c["Away_Team"] == tb))]
        assert len(ia) == 1 and len(ib) == 1, f"team swap {ta}<->{tb} {date}: matched {len(ia)}/{len(ib)}"
        ia, ib = ia[0], ib[0]
        # replace ta with tb in its slot (both code + name), and tb with ta in its slot
        for i, old, new in ((ia, ta, tb), (ib, tb, ta)):
            side = "Home" if c.at[i, "Home_Team"] == old else "Away"
            c.at[i, side + "_Team"] = new
            c.at[i, side + "_Team_Name"] = new   # names are still team codes pre-assign_names
        print(f"  team swap {ta}<->{tb} on {date}")


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    print("matchup swaps:")
    do_matchup_swaps(c)
    print("team swaps:")
    do_team_swaps(c)
    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl (next: checks.py)")
    else:
        print("\n(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
