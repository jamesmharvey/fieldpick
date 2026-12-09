"""Post-hoc afternoon-preference polish: move AFTERNOON_TEAMS (coaches who asked for
afternoon games) into later slots via same-Sunday slot swaps.

For each afternoon-pref team's EARLY game (start < 12:00) it finds a later slot (start
>= 12:00) the same Sunday, same division, and exchanges the two matchups' slots so the
pref team lands in the afternoon slot. A swap is kept only if it:
  (a) creates NO shared-coach time overlap  (hard — checks_.py must stay clean),
  (b) does not add a bad shared-coach back-to-back (total bad-b2b never rises), and
  (c) obeys the field-preservation rule: SAME-field swaps are always allowed (field counts and
      the WSD3/Tepper hard bands are invariant); CROSS-field swaps are allowed only when
      NEITHER field is WSD3 or Tepper. Same-field is preferred (no field-balance change).
Opponents and home/away are invariant under a slot exchange.

Dry-run by default (prints proposed swaps + before/after afternoon counts + who absorbs
the early games); --apply writes data/calendar.pkl.
Usage: python fieldpick/afternoon_swaps.py [--apply] [--pkl PATH]
"""

import sys
from collections import defaultdict

sys.path.insert(0, "fieldpick")

from frametools import load_frame, save_frame
from inputs import COACH_CONFLICTS
import pulpFall as P

AFTERNOON = 12 * 60                                   # "afternoon" = start >= 12:00
BANDED = {"West Sunset - Field 3", "Tepper - Field 1"}  # never cross-field-swap these
B2B_GAP = 30
AFT_TEAMS = P.AFTERNOON_TEAMS

PARTNERS = defaultdict(set)
for _a, _b in COACH_CONFLICTS:
    PARTNERS[_a].add(_b)
    PARTNERS[_b].add(_a)


def _mins(hhmm):
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def _overlaps_partner(g, team, date, s, e, ignore_ids):
    for p in PARTNERS.get(team, ()):
        pg = g[(g["Date"] == date) & ((g["Home_Team"] == p) | (g["Away_Team"] == p))
               & (~g["Game_ID"].isin(ignore_ids))]
        for _, r in pg.iterrows():
            if _mins(r["Start"]) < e and s < _mins(r["End"]):
                return True
    return False


def _bad_b2b_count(g):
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


def _aft_count(g, team, after_min):
    tg = g[(g["Home_Team"] == team) | (g["Away_Team"] == team)]
    return sum(1 for _, r in tg.iterrows() if _mins(r["Start"]) >= after_min)


def run(path="data/calendar.pkl", apply=False, only=None, relax_b2b=False,
        relax_overlap=False, after_min=AFTERNOON):
    c = load_frame(path)
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")].copy()
    base_b2b = _bad_b2b_count(g)

    teams_to_do = [only] if only else sorted(AFT_TEAMS)
    before = {t: _aft_count(g, t, after_min) for t in teams_to_do}
    swaps, absorbed = [], defaultdict(int)

    for team in teams_to_do:
        trows = g[(g["Home_Team"] == team) | (g["Away_Team"] == team)]
        if trows.empty:
            continue
        div = trows.iloc[0]["Intended_Division"]
        for i1 in list(trows.index):
            r1 = g.loc[i1]
            if _mins(r1["Start"]) >= after_min:
                continue                                  # already at/after the target
            date, f1 = r1["Date"], r1["Full_Field"]
            cand = g[(g["Date"] == date) & (g["Intended_Division"] == div) & (g.index != i1)
                     & (g["Home_Team"] != team) & (g["Away_Team"] != team)]
            cand = [i for i in cand.index if _mins(g.at[i, "Start"]) >= after_min]
            # same-field first, then latest start
            cand.sort(key=lambda i: (0 if g.at[i, "Full_Field"] == f1 else 1, -_mins(g.at[i, "Start"])))
            for i2 in cand:
                f2 = g.at[i2, "Full_Field"]
                if f2 != f1 and (f1 in BANDED or f2 in BANDED):
                    continue                              # cross-field can't touch WSD3/Tepper
                tB = (g.at[i1, "Home_Team"], g.at[i1, "Away_Team"])   # pref's matchup
                tA = (g.at[i2, "Home_Team"], g.at[i2, "Away_Team"])   # the later matchup
                s2, e2 = _mins(g.at[i2, "Start"]), _mins(g.at[i2, "End"])
                s1, e1 = _mins(g.at[i1, "Start"]), _mins(g.at[i1, "End"])
                ign = {g.at[i1, "Game_ID"], g.at[i2, "Game_ID"]}
                if not relax_overlap and (_overlaps_partner(g, tB[0], date, s2, e2, ign) or
                        _overlaps_partner(g, tB[1], date, s2, e2, ign) or
                        _overlaps_partner(g, tA[0], date, s1, e1, ign) or
                        _overlaps_partner(g, tA[1], date, s1, e1, ign)):
                    continue
                for col in ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name"):
                    g.at[i1, col], g.at[i2, col] = g.at[i2, col], g.at[i1, col]
                if not relax_b2b and _bad_b2b_count(g) > base_b2b:
                    for col in ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name"):
                        g.at[i1, col], g.at[i2, col] = g.at[i2, col], g.at[i1, col]
                    continue
                kind = "same-field" if f2 == f1 else "CROSS-field"
                swaps.append(f"  {team}: {str(date)[:10]} {g.at[i1,'Start']}@{f1} -> "
                             f"{g.at[i2,'Start']}@{f2}  ({kind}; early game goes to {tA[0]}/{tA[1]})")
                for t in tA:
                    absorbed[t] += 1
                break

    after = {t: _aft_count(g, t, after_min) for t in teams_to_do}
    thr = f"{after_min // 60:02d}:{after_min % 60:02d}"
    print(f"Proposed swaps ({len(swaps)}):")
    for s in swaps:
        print(s)
    print(f"\ngames at >= {thr} per pref team (of 9):")
    for t in teams_to_do:
        print(f"   {t:<12} {before[t]} -> {after[t]}")
    print("\nteams absorbing an early game (count):")
    for t, n in sorted(absorbed.items(), key=lambda x: -x[1]):
        print(f"   {t:<12} +{n}")
    final_b2b = _bad_b2b_count(g)
    print(f"\nbad-b2b: base {base_b2b} -> {final_b2b}  "
          f"({'OK (not worsened)' if final_b2b <= base_b2b else 'WORSENED — bug!'})")

    if apply and swaps:
        c.loc[g.index] = g
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl  (then: ./run.sh --publish-only)")
    elif swaps:
        print("\n(dry run; rerun with --apply to write data/calendar.pkl)")


if __name__ == "__main__":
    argv = sys.argv[1:]
    path = "data/calendar.pkl"
    if "--pkl" in argv:
        path = argv[argv.index("--pkl") + 1]
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    after_min = AFTERNOON
    if "--after" in argv:
        hh, mm = argv[argv.index("--after") + 1].split(":")
        after_min = int(hh) * 60 + int(mm)
    run(path=path, apply="--apply" in argv, only=only,
        relax_b2b="--relax-b2b" in argv, relax_overlap="--relax-overlap" in argv,
        after_min=after_min)
