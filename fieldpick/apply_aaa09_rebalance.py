"""Rebalance AAA Tepper: AAA_09 landed at 3 Tepper games (cascade side effect). Swap the
11/08 Tepper 8:30 matchup (AAA_09 v AAA_08) with the 11/08 09:00 Rossi matchup (AAA_03 v
AAA_04) -- both AAA_03/AAA_04 have 1 Tepper. Result: AAA_09 3->2, AAA_08 2->1, AAA_03/04
1->2, so every AAA team is at 1-2. Matchup swap (opponents/home-away preserved); none of
the four teams has a shared-coach conflict, so no overlap risk. Applied ON TOP of the
current schedule. Dry-run default; --apply writes data/calendar.pkl.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    d = c["Date"].astype(str).str.startswith("2026-11-08")
    ai = c.index[d & (c["Full_Field"] == "Tepper - Field 1") & (c["Start"] == "08:30")]
    bi = c.index[d & (c["Full_Field"] == "Rossi - Field 2") & (c["Start"] == "09:00")]
    assert len(ai) == 1 and len(bi) == 1, f"matched {len(ai)}/{len(bi)}"
    ai, bi = ai[0], bi[0]
    assert {c.at[ai, "Home_Team"], c.at[ai, "Away_Team"]} == {"AAA_09", "AAA_08"}, c.at[ai, "Home_Team"]
    assert {c.at[bi, "Home_Team"], c.at[bi, "Away_Team"]} == {"AAA_03", "AAA_04"}, c.at[bi, "Home_Team"]
    print(f"swap Tepper 8:30 ({c.at[ai,'Home_Team']}v{c.at[ai,'Away_Team']}) <-> "
          f"Rossi 9:00 ({c.at[bi,'Home_Team']}v{c.at[bi,'Away_Team']})")
    for col in SWAP_COLS:
        c.at[ai, col], c.at[bi, col] = c.at[bi, col], c.at[ai, col]
    if apply:
        save_frame(c, "calendar.pkl")
        print("applied -> data/calendar.pkl (next: checks.py)")
    else:
        print("(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
