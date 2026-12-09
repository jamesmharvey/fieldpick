"""League president's addition to the Laurel Hill hypothetical: swap the UF/LF
Larsen<->Laurel Hill venue assignment so Kevin Coach05's Sunday is West Sunset 9-12
(Seniors_04) then LARSEN 14-17 (LowerFarm_01) -- minutes apart -- instead of a
cross-town run to Laurel Hill.

Both fields have identical slot structures (TB 9-11 / x 11-2 / y 14-17), so this is a
pure venue exchange at matching times: the 11:00 games trade fields (UF -> Laurel Hill,
Rookie -> Larsen) and the 14:00 games trade fields (LF -> Larsen, Rookie -> Laurel Hill).
TB 9-11 stays put on both. NO times change, so every coach time-overlap is untouched;
what can shift is back-to-back travel for coaches spanning the 11:00/14:00 handoffs --
run hypo_b2b_scan.py before/after to compare.

FINAL ARRANGEMENT: weeks 2 and 9 keep the ORIGINAL
Larsen/Laurel Hill split (UF at Larsen -> short 0-min hop to AA_06's 14:00 game for
Coach10; Kevin has a 2-hour gap those weeks so his longer drive costs nothing);
the other 7 weeks carry the swap (LF at Larsen for Kevin). The swap is symmetric,
so re-running it on a week reverts that week -- weeks 2/9 were reverted by
`--weeks "Week 2,Week 9"` after the initial all-weeks apply.

Operates on data/calendar_laurelhill_hypo.pkl IN PLACE (the hypothetical, not the
published schedule). Dry-run default; --apply writes. --weeks "Week 2,Week 9"
restricts which weeks are swapped/reverted.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

# field-identity columns ride together; teams/divisions/times stay put
FIELD_COLS = ("Full_Field", "Location", "Field", "Region", "Size", "Type", "Infield")


def run(apply=False, weeks=None):
    c = load_frame("data/calendar_laurelhill_hypo.pkl")
    isl = c["Location"].isin(["Larsen", "Laurel Hill"])
    for wk in sorted(c.loc[isl, "Week_Name"].unique()):
        if weeks and wk not in weeks:
            continue
        for start in ("11:00", "14:00"):
            m = isl & (c["Week_Name"] == wk) & (c["Start"] == start)
            idx = c.index[m]
            assert len(idx) == 2, f"{wk} {start}: {len(idx)} rows"
            a, b = idx
            for col in FIELD_COLS:
                c.at[a, col], c.at[b, col] = c.at[b, col], c.at[a, col]
        row = c[isl & (c["Week_Name"] == wk)].sort_values(["Location", "Start"])
        print(f"  {wk}: " + " | ".join(f"{r['Location'][:6]} {r['Start']} {r['Intended_Division']}"
                                       for _, r in row.iterrows()))
    if apply:
        save_frame(c, "calendar_laurelhill_hypo.pkl")
        print("\napplied -> data/calendar_laurelhill_hypo.pkl")
    else:
        print("\n(dry run; --apply to write)")


if __name__ == "__main__":
    wks = None
    if "--weeks" in sys.argv:
        wks = set(sys.argv[sys.argv.index("--weeks") + 1].split(","))
    run(apply="--apply" in sys.argv, weeks=wks)
