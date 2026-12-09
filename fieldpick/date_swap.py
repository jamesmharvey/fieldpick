"""Whole-day schedule swap: exchange every matchup between two Sundays.

Fall Sundays all share an identical slot structure (same set of Full_Field/Start
slots, 41 of them) and fall has NO cross-day constraints, so swapping the entire
game content of two dates is provably constraint-preserving: every matchup keeps
its field, time-of-day, opponent and home/away -- only its DATE changes. Hence
field counts (incl. the WSD3/Tepper hard bands), per-field home/away, early-start
counts, and shared-coach conflict/back-to-back profiles are ALL invariant: both
teams of every shared-coach pair move together, so each day simply inherits the
other day's (already-clean) within-day profile.

Slots are paired by (Full_Field, Start); the matchup columns move with the game
(Home_Team, Away_Team, their Names, and Division). Division matters for the
Juniors/Seniors *shared* West Sunset slots, where the same (field, time) slot can
hold a Seniors game on one date and a Juniors game on the other -- so the
division label has to travel with the matchup or the game gets misfiled in the
Analysis/division tabs. For every dedicated (non-shared) slot the two paired rows
carry the same Division, so swapping it there is a harmless no-op. Date/Week/
Game_ID/Sunset metadata stays with the row (Game_ID is a per-slot id, not a
per-matchup one).

Dry-run by default (prints the swap summary + optional per-team before/after);
--apply writes data/calendar.pkl. Then: python fieldpick/checks.py && publish.

Usage:
  python fieldpick/date_swap.py --date-a 2026-09-20 --date-b 2026-10-25 [--team AAA_06] [--apply] [--pkl PATH]
"""

import sys

sys.path.insert(0, "fieldpick")

from frametools import load_frame, save_frame  # noqa: E402

MATCH_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name", "Division")


def _team_sched(c, team):
    """team -> list of (date, start, end, field, home/away, opponent) sorted by date."""
    g = c[(c["Home_Team"] == team) | (c["Away_Team"] == team)]
    rows = []
    for _, r in g.iterrows():
        home = r["Home_Team"] == team
        opp = r["Away_Team"] if home else r["Home_Team"]
        rows.append((str(r["Date"])[:10], r["Start"], r["End"], r["Full_Field"],
                     "home" if home else "away", opp))
    return sorted(rows)


def _slot_index(sub):
    idx = {}
    for i, r in sub.iterrows():
        key = (r["Full_Field"], r["Start"])
        assert key not in idx, f"duplicate slot {key} on one date"
        idx[key] = i
    return idx


def run(date_a, date_b, path="data/calendar.pkl", apply=False, team=None):
    c = load_frame(path)
    A = c[c["Date"].astype(str).str.startswith(date_a)]
    B = c[c["Date"].astype(str).str.startswith(date_b)]
    if A.empty or B.empty:
        raise SystemExit(f"no rows for {date_a} ({len(A)}) or {date_b} ({len(B)})")

    a_idx, b_idx = _slot_index(A), _slot_index(B)
    if set(a_idx) != set(b_idx):
        diff = set(a_idx) ^ set(b_idx)
        raise SystemExit(f"slot sets differ between dates; symmetric diff: {diff}")

    before = _team_sched(c, team) if team else None

    n_moved = 0
    for key, ia in a_idx.items():
        ib = b_idx[key]
        # identical slots must intend the same division; guards against a bad pairing
        assert c.at[ia, "Intended_Division"] == c.at[ib, "Intended_Division"], \
            f"intended-division mismatch at {key}"
        for col in MATCH_COLS:
            c.at[ia, col], c.at[ib, col] = c.at[ib, col], c.at[ia, col]
        if str(c.at[ia, "Home_Team"]) or str(c.at[ib, "Home_Team"]):
            n_moved += 1

    print(f"Whole-day swap: {date_a}  <->  {date_b}   ({len(a_idx)} slots paired)")

    if team:
        after = _team_sched(c, team)
        bset = {r[0]: r for r in before}
        print(f"\n{team} schedule (only changed dates marked *):")
        for r in after:
            mark = "  *changed" if bset.get(r[0]) != r else ""
            tep = "  <-- TEPPER" if r[3] == "Tepper - Field 1" else ""
            print(f"  {r[0]}  {r[1]}-{r[2]}  {r[3]:<26} {r[4]} vs {r[5]}{tep}{mark}")
        tep_dates = sorted(r[0] for r in after if r[3] == "Tepper - Field 1")
        print(f"\n  {team} Tepper dates: {', '.join(tep_dates) or '(none)'}")

    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl  (next: python fieldpick/checks.py, then publish)")
    else:
        print("\n(dry run; rerun with --apply to write data/calendar.pkl)")


if __name__ == "__main__":
    argv = sys.argv[1:]

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default

    da, db = opt("--date-a"), opt("--date-b")
    if not da or not db:
        raise SystemExit("required: --date-a YYYY-MM-DD --date-b YYYY-MM-DD")
    run(da, db, path=opt("--pkl", "data/calendar.pkl"),
        apply="--apply" in argv, team=opt("--team"))
