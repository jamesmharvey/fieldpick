"""Consecutive-week same-FIELD streak report — a nitpick the count reports miss.

Field-balance counts how MANY games a team plays at each field, but not their ORDER. A
team can be within fair share yet still play the same field several Sundays running —
"why are the Cubs at Balboa five weeks straight?" This walks each team's week 1..9 field
sequence and flags the longest same-field run at or above THRESHOLD.

(Start-TIME streaks were tried and dropped: each division has one characteristic slot —
Tee Ball 9:00, Upper Farm 11:00, Minors AA 14:00 — so a time streak is structural, not a
scheduling artifact. Meaningful time fairness is the early-start balance in balance_report.)

Usage: python fieldpick/consecutive_check.py [--pkl PATH] [--threshold N]
"""

import sys

sys.path.insert(0, "fieldpick")

from frametools import load_frame

THRESHOLD = 4  # a run this long or longer gets flagged


def _seq(games, team, weeks):
    """(field, start) per week for team, in week order; None for a missing week."""
    out = []
    for w in weeks:
        r = games[(games["Week_Number"] == w) &
                  ((games["Home_Team"] == team) | (games["Away_Team"] == team))]
        out.append((r.iloc[0]["Full_Field"], r.iloc[0]["Start"]) if not r.empty else None)
    return out


def _max_run(vals):
    """Longest run of equal, non-None consecutive values; returns (len, value)."""
    best_n, best_v, n, prev = 0, None, 0, object()
    for v in vals:
        if v is not None and v == prev:
            n += 1
        else:
            n = 1 if v is not None else 0
        prev = v if v is not None else object()
        if n > best_n:
            best_n, best_v = n, v
    return best_n, best_v


def review(path="data/calendar.pkl", threshold=THRESHOLD):
    c = load_frame(path)
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]
    weeks = sorted(g["Week_Number"].dropna().unique(), key=int)

    flagged = []
    for div in sorted(g["Division"].dropna().unique()):
        gd = g[g["Division"] == div]
        teams = sorted(set(gd["Home_Team"]) | set(gd["Away_Team"]))
        for t in teams:
            seq = _seq(gd, t, weeks)
            fn, fv = _max_run([s[0] if s else None for s in seq])
            if fn >= threshold:
                flagged.append((t, fn, fv))

    print(f"Consecutive same-field streaks (flagging runs >= {threshold} of {len(weeks)} weeks)\n")
    if not flagged:
        print(f"  none — no team repeats a field {threshold}+ weeks running.")
    for t, fn, fv in sorted(flagged, key=lambda x: -x[1]):
        print(f"  {t:<15} {fn} wks straight @ {fv}")
    print(f"\n{len(flagged)} team(s) flagged.")


if __name__ == "__main__":
    argv = sys.argv[1:]
    path, thr = "data/calendar.pkl", THRESHOLD
    if "--pkl" in argv:
        i = argv.index("--pkl"); path = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    if "--threshold" in argv:
        i = argv.index("--threshold"); thr = int(argv[i + 1])
    review(path=path, threshold=thr)
