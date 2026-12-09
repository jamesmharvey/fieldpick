"""Per-division, per-field spread vs fair share — the "nitpicky reviewer" field report.

For every division and every field it hosts, compute the fair-share band [floor, ceil]
(fair = 2*games_at_field / teams, matching pulpFall._field_penalties) and each team's
actual game count there. Flags teams BELOW floor (e.g. 0 games at a field others play)
and ABOVE ceil (hogging), which is exactly what a reviewer notices on low-volume fields.

Shared-coach ("exempt") teams are marked [x]: they're coach-forced and expected to bend,
so the teams to care about are the UNMARKED (non-exempt) ones outside the band.

Usage:
    python fieldpick/field_spread.py [division]           # one division, or all if omitted
    python fieldpick/field_spread.py --summary            # one-line totals per division
    python fieldpick/field_spread.py --pkl PATH [division] # a specific calendar pickle
"""

import sys
import math

sys.path.insert(0, "fieldpick")

from frametools import load_frame
from inputs import COACH_CONFLICTS

EXEMPT = {t for pair in COACH_CONFLICTS for t in pair}


def _counts(games, teams, field):
    sub = games[games["Full_Field"] == field]
    c = {t: 0 for t in teams}
    for _, r in sub.iterrows():
        c[r["Home_Team"]] += 1
        c[r["Away_Team"]] += 1
    return c


def review(path="data/calendar.pkl", only=None, summary=False):
    c = load_frame(path)
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]
    divisions = [only] if only else sorted(g["Division"].dropna().unique())

    grand_out = grand_out_ne = 0
    for div in divisions:
        gd = g[g["Division"] == div]
        teams = sorted(set(gd["Home_Team"]) | set(gd["Away_Team"]))
        n = len(teams)
        div_out = div_out_ne = 0
        lines = []
        for fld in sorted(gd["Full_Field"].unique()):
            sub = gd[gd["Full_Field"] == fld]
            ngames = len(sub)
            fair = 2 * ngames / n
            lo, hi = math.floor(fair), math.ceil(fair)
            counts = _counts(gd, teams, fld)
            below = [t for t in teams if counts[t] < lo]
            above = [t for t in teams if counts[t] > hi]
            below_ne = [t for t in below if t not in EXEMPT]
            above_ne = [t for t in above if t not in EXEMPT]
            out = len(below) + len(above)
            out_ne = len(below_ne) + len(above_ne)
            div_out += out
            div_out_ne += out_ne
            if not summary:
                dist = {}
                for t in teams:
                    dist[counts[t]] = dist.get(counts[t], 0) + 1
                diststr = " ".join(f"{k}×{v}" for k, v in sorted(dist.items()))
                flag = ""
                if out_ne:
                    names = ", ".join(f"{t}={counts[t]}" for t in below_ne + above_ne)
                    flag = f"   <-- {out_ne} non-exempt off: {names}"
                elif out:
                    flag = f"   ({out} off, all coach-forced)"
                lines.append(f"    {fld:<28} {ngames:>2}g fair {fair:>4.1f} [{lo},{hi}]  "
                             f"counts {diststr}{flag}")
        grand_out += div_out
        grand_out_ne += div_out_ne
        if summary:
            print(f"  {div:<14} {div_out:>3} cells off fair  ({div_out_ne} non-exempt)")
        else:
            print(f"\n{div}: {n} teams, {len(gd)} games  |  {div_out} cells off fair "
                  f"({div_out_ne} non-exempt)")
            for ln in lines:
                print(ln)

    print(f"\nTOTAL: {grand_out} team-field cells outside fair band; "
          f"{grand_out_ne} of them non-exempt (the ones reviewers flag).")


if __name__ == "__main__":
    argv = sys.argv[1:]
    summary = "--summary" in argv
    argv = [a for a in argv if a != "--summary"]
    path = "data/calendar.pkl"
    if "--pkl" in argv:
        i = argv.index("--pkl")
        path = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    review(path=path, only=argv[0] if argv else None, summary=summary)
