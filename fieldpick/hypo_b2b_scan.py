"""Scan a calendar pickle for shared-coach BACK-TO-BACKS: same-day transitions where a
coach's two teams play within B2B_GAP (30 min), listing the field pair and whether it's
in B2B_OK_SETS (same complex / drivable) or same-field. Usage:

    python fieldpick/hypo_b2b_scan.py [pickle-name]     (default calendar_laurelhill_hypo.pkl)

Also reports division-level 11:00 HANDOFFS at Larsen + Laurel Hill (TB 9-11 -> who's at
11:00 on the same field) -- the short transition between adjacent games across the
Larsen/Laurel Hill venue swap. Read-only.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402
from inputs import COACH_CONFLICTS, B2B_OK_SETS  # noqa: E402

name = sys.argv[1] if len(sys.argv) > 1 else "calendar_laurelhill_hypo.pkl"
c = load_frame(f"data/{name}")
g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]
GAP = 30


def mins(x):
    return int(x[:2]) * 60 + int(x[3:5])


def games_of(t):
    m = (g["Home_Team"] == t) | (g["Away_Team"] == t)
    return [(r["Week_Name"], mins(r["Start"]), mins(r["End"]), r["Full_Field"], r["Start"])
            for _, r in g[m].iterrows()]


def b2b_ok(f1, f2):
    return f1 == f2 or any(f1 in s and f2 in s for s in B2B_OK_SETS)


print(f"== coach back-to-backs (gap <= {GAP} min) in {name} ==")
n = 0
for a, b in COACH_CONFLICTS:
    for wk, s1, e1, f1, st1 in games_of(a):
        for wk2, s2, e2, f2, st2 in games_of(b):
            if wk != wk2:
                continue
            first, second = ((a, e1, f1), (b, s2, f2)) if s2 >= e1 else ((b, e2, f2), (a, s1, f1))
            gap = second[1] - first[1] if second[1] >= first[1] else None
            if gap is not None and gap <= GAP:
                ok = "ok (same/OK-set)" if b2b_ok(f1, f2) else "TIGHT TRAVEL"
                print(f"  {wk}: {first[0]} ends @{first[1]//60}:{first[1]%60:02d} {first[2][:20]:20}"
                      f" -> {second[0]} starts (+{gap}m) {second[2][:20]:20} [{ok}]")
                n += 1
print(f"  total: {n}")

print("\n== 11:00 handoffs at Larsen / Laurel Hill (TB 9-11 -> same-field 11:00 game) ==")
for loc in ("Larsen", "Laurel Hill"):
    sub = g[g["Location"] == loc]
    wk1 = sub[sub["Week_Name"] == "Week 1"].sort_values("Start")
    seq = " -> ".join(f"{r['Start']} {r['Intended_Division']}" for _, r in wk1.iterrows())
    print(f"  {loc}: {seq}   (same all 9 weeks)")
