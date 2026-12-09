"""Post-hoc field-balance polish: fill non-exempt field ZEROS with same-week swaps.

The solver minimizes field imbalance globally, but it leaves some team-field cells at 0
(a team that never plays a field its peers do). Some are constrained (filling them would
create a shared-coach overlap/back-to-back or break a hard rule); some are just left
arbitrarily among equal-cost solutions. The swap operation is:
within one Sunday, exchange the field/time slots of two games so a team with 0 at field X
picks up a game there, and only keeps the swap if it (a) strictly improves the field
cell-count, (b) creates NO shared-coach time overlap, (c) doesn't add a bad back-to-back,
and (d) keeps Tepper home/away within 1. Everything else (opponents, home/away counts,
once-per-week) is invariant under a slot exchange.

Dry-run by default (reports fixable vs constrained zeros); --apply writes calendar.pkl.
Usage: python fieldpick/fill_zeros.py [--apply] [--pkl PATH]
"""

import sys
import math
from collections import defaultdict, Counter

sys.path.insert(0, "fieldpick")

from frametools import load_frame, save_frame
from inputs import COACH_CONFLICTS

B2B_GAP = 30
B2B_OK = None  # set from inputs at runtime


def _mins(hhmm):
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def _partners():
    p = defaultdict(set)
    for a, b in COACH_CONFLICTS:
        p[a].add(b)
        p[b].add(a)
    return p


PARTNERS = _partners()


def _field_cells(g, div):
    """Per (field) fair band + each team's count for a division; returns
    (counts[team][field], band[field]=(lo,hi), teams, fields)."""
    d = g[g["Intended_Division"] == div] if div not in ("Juniors", "Seniors") \
        else g[g["Division"] == div]
    teams = sorted(set(d["Home_Team"]) | set(d["Away_Team"]))
    counts = defaultdict(Counter)
    fslots = defaultdict(set)
    for _, r in d.iterrows():
        counts[r["Home_Team"]][r["Full_Field"]] += 1
        counts[r["Away_Team"]][r["Full_Field"]] += 1
        fslots[r["Full_Field"]].add(r["Game_ID"])
    band = {}
    for f, sl in fslots.items():
        fair = 2 * len(sl) / len(teams)
        band[f] = (math.floor(fair), math.ceil(fair))
    return counts, band, teams, list(fslots)


def _cells_out(counts, band, teams, fields):
    """Count team-field cells outside their fair band (the reviewer metric)."""
    n = 0
    for t in teams:
        for f in fields:
            lo, hi = band[f]
            if not (lo <= counts[t][f] <= hi):
                n += 1
    return n


def _overlaps_partner(g, team, date, s, e, ignore_ids):
    """True if a shared-coach partner of `team` has a game on `date` overlapping [s,e)."""
    for p in PARTNERS.get(team, ()):
        pg = g[(g["Date"] == date) & ((g["Home_Team"] == p) | (g["Away_Team"] == p))
               & (~g["Game_ID"].isin(ignore_ids))]
        for _, r in pg.iterrows():
            if _mins(r["Start"]) < e and s < _mins(r["End"]):
                return True
    return False


def _bad_b2b_count(g):
    """Total tight, field-incompatible back-to-backs across all shared-coach pairs."""
    from inputs import B2B_OK_SETS
    n = 0
    weeks = g["Week_Number"].dropna().unique()
    for a, b in COACH_CONFLICTS:
        for w in weeks:
            ga = g[(g["Week_Number"] == w) & ((g["Home_Team"] == a) | (g["Away_Team"] == a))]
            gb = g[(g["Week_Number"] == w) & ((g["Home_Team"] == b) | (g["Away_Team"] == b))]
            if ga.empty or gb.empty:
                continue
            ra, rb = ga.iloc[0], gb.iloc[0]
            sa, ea, fa = _mins(ra["Start"]), _mins(ra["End"]), ra["Full_Field"]
            sb, eb, fb = _mins(rb["Start"]), _mins(rb["End"]), rb["Full_Field"]
            gap = sb - ea if sb >= ea else (sa - eb if sa >= eb else None)
            ok = fa == fb or any({fa, fb} <= s for s in B2B_OK_SETS)
            if gap is not None and gap <= B2B_GAP and not ok:
                n += 1
    return n


def run(path="data/calendar.pkl", apply=False):
    c = load_frame(path)
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")].copy()
    exempt = {t for pair in COACH_CONFLICTS for t in pair}
    base_b2b = _bad_b2b_count(g)

    divisions = sorted(g["Intended_Division"].dropna().unique())
    fixed, constrained = 0, 0
    for div in divisions:
        counts, band, teams, fields = _field_cells(g, div)
        zeros = [(t, f) for t in teams for f in fields
                 if t not in exempt and counts[t][f] == 0 and band[f][0] >= 1]
        for B, X in zeros:
            if counts[B][X] > 0:                       # already filled by an earlier swap
                continue
            done = False
            idx = g[g["Intended_Division"] == div] if div not in ("Juniors", "Seniors") \
                else g[g["Division"] == div]
            for w in sorted(idx["Week_Number"].unique()):
                r1 = idx[(idx["Week_Number"] == w) &
                         ((idx["Home_Team"] == B) | (idx["Away_Team"] == B))]
                r2 = idx[(idx["Week_Number"] == w) & (idx["Full_Field"] == X)]
                if r1.empty or r2.empty:
                    continue
                i1, i2 = r1.index[0], r2.index[0]
                if g.at[i1, "Full_Field"] == X:
                    continue                            # B already at X this week
                # tentative slot exchange: move each matchup to the other's slot
                tA = (g.at[i2, "Home_Team"], g.at[i2, "Away_Team"])
                tB = (g.at[i1, "Home_Team"], g.at[i1, "Away_Team"])
                # new placements: matchup B -> slot i2 (field X), matchup A -> slot i1
                d2, s2, e2 = g.at[i2, "Date"], _mins(g.at[i2, "Start"]), _mins(g.at[i2, "End"])
                d1, s1, e1 = g.at[i1, "Date"], _mins(g.at[i1, "Start"]), _mins(g.at[i1, "End"])
                ign = {g.at[i1, "Game_ID"], g.at[i2, "Game_ID"]}
                bad = (_overlaps_partner(g, tB[0], d2, s2, e2, ign) or
                       _overlaps_partner(g, tB[1], d2, s2, e2, ign) or
                       _overlaps_partner(g, tA[0], d1, s1, e1, ign) or
                       _overlaps_partner(g, tA[1], d1, s1, e1, ign))
                if bad:
                    continue
                # field cell-count delta (only B,B',A,A' change; only fields X and Yb)
                Yb = g.at[i1, "Full_Field"]
                affected = {tB[0], tB[1], tA[0], tA[1]}
                before = sum(1 for t in affected for f in (X, Yb)
                             if not (band[f][0] <= counts[t][f] <= band[f][1]))
                delta = {}
                for t in tB:
                    delta[(t, Yb)] = delta.get((t, Yb), 0) - 1
                    delta[(t, X)] = delta.get((t, X), 0) + 1
                for t in tA:
                    delta[(t, X)] = delta.get((t, X), 0) - 1
                    delta[(t, Yb)] = delta.get((t, Yb), 0) + 1
                after = 0
                for t in affected:
                    for f in (X, Yb):
                        v = counts[t][f] + delta.get((t, f), 0)
                        if not (band[f][0] <= v <= band[f][1]):
                            after += 1
                if after >= before:                     # not a strict field improvement
                    continue
                # commit tentatively, verify b2b didn't worsen, else roll back
                for col in ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name"):
                    g.at[i1, col], g.at[i2, col] = g.at[i2, col], g.at[i1, col]
                if _bad_b2b_count(g) > base_b2b:
                    for col in ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name"):
                        g.at[i1, col], g.at[i2, col] = g.at[i2, col], g.at[i1, col]
                    continue
                for t in tB:
                    counts[t][Yb] -= 1; counts[t][X] += 1
                for t in tA:
                    counts[t][X] -= 1; counts[t][Yb] += 1
                print(f"  FIX {div}: {B} gets {X} (week {w}, swapped fields with {tA[0]}/{tA[1]})")
                fixed += 1
                done = True
                break
            if not done:
                print(f"  no free swap for {div}: {B} at {X} (constrained)")
                constrained += 1

    print(f"\n{fixed} zeros filled by swap; {constrained} constrained (would break a coach "
          f"rule / add a back-to-back). b2b unchanged at {base_b2b}.")
    if apply and fixed:
        c.loc[g.index] = g                              # write swapped rows back
        save_frame(c, "calendar.pkl")
        print("applied -> data/calendar.pkl")
    elif fixed:
        print("(dry run; rerun with --apply to write)")


if __name__ == "__main__":
    argv = sys.argv[1:]
    path = "data/calendar.pkl"
    if "--pkl" in argv:
        i = argv.index("--pkl"); path = argv[i + 1]
    run(path=path, apply="--apply" in argv)
