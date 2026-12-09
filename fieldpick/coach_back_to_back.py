"""Report back-to-back games for shared coaches (the COACH_CONFLICTS team pairs).

A coach with two teams can't have them play at OVERLAPPING times — that's a hard
constraint, enforced (0 overlaps). But consecutive games are allowed, and a *tight*
gap between games at *different* fields is a problem: the coach physically can't be
at the end of one and the start of the other. Cross-region (SF <-> TI/Treasure
Island) is the worst case.

For each shared-coach pair, each of the 9 Sundays: find both teams' games, compute
the gap (minutes between one ending and the other starting), and note same field /
same region. Read-only; changes nothing.

Usage: python fieldpick/coach_back_to_back.py [path/to/calendar.pkl]
"""

import sys

sys.path.insert(0, "fieldpick")

from frametools import load_frame
from inputs import COACH_CONFLICTS, short_division_code

TIGHT = 30  # minutes: a same-region field change under this is "tight"; cross-region
            # is effectively impossible at any gap this small


def _mins(hhmm):
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def _short(team):
    div, num = team.rsplit("_", 1)
    return f"{short_division_code.get(div, div)}_{num}"


def _game(games, team, week):
    rows = games[(games["Week_Number"] == week) &
                 ((games["Home_Team"] == team) | (games["Away_Team"] == team))]
    if rows.empty:
        return None
    r = rows.iloc[0]
    return {"s": _mins(r["Start"]), "e": _mins(r["End"]), "field": r["Full_Field"],
            "region": r["Region"], "start": r["Start"], "end": r["End"]}


def report(path="data/calendar.pkl"):
    c = load_frame(path)
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]
    weeks = sorted(g["Week_Number"].dropna().unique(), key=int)

    flagged = []           # (a, b, week, earlier, later, gap, note)
    tot_b2b = tot_flag = 0

    print(f"Shared-coach back-to-back scan ({len(COACH_CONFLICTS)} coaches, {len(weeks)} Sundays)")
    print("gap = minutes between one game ending and the other starting; b2b = gap 0\n")

    for a, b in COACH_CONFLICTS:
        gaps, b2b, same_field_b2b = [], 0, 0
        for w in weeks:
            ga, gb = _game(g, a, w), _game(g, b, w)
            if not ga or not gb:
                continue
            if ga["s"] <= gb["s"]:
                e, l, et, lt = ga, gb, _short(a), _short(b)
            else:
                e, l, et, lt = gb, ga, _short(b), _short(a)
            gap = l["s"] - e["e"]
            gaps.append(gap)
            same_field = e["field"] == l["field"]
            same_region = e["region"] == l["region"]
            if gap == 0:
                tot_b2b += 1
                b2b += 1
                if same_field:
                    same_field_b2b += 1
            # flag physically-hard transitions
            note = None
            if gap < 0:
                note = "OVERLAP (should not happen!)"
            elif not same_region and gap < TIGHT + 15:
                note = f"CROSS-REGION ({e['region']}->{l['region']}), only {gap}min"
            elif not same_field and gap < TIGHT:
                note = f"diff field, only {gap}min"
            if note:
                tot_flag += 1
                flagged.append((w, et, e, lt, l, gap, note))

        sfx = f", {same_field_b2b} same-field" if b2b else ""
        print(f"  {_short(a):>7} + {_short(b):<7}  gaps(min)={gaps}  |  {b2b} back-to-back{sfx}")

    print(f"\n{tot_b2b} back-to-back game-pairs total; {tot_flag} physically tight (flagged below):")
    if not flagged:
        print("  none — every tight/consecutive pair is same-field or has travel time.")
    for w, et, e, lt, l, gap, note in flagged:
        print(f"  Week {w}: {et} {e['start']}-{e['end']} @ {e['field']}  ->  "
              f"{lt} {l['start']}-{l['end']} @ {l['field']}   [{note}]")


if __name__ == "__main__":
    report(sys.argv[1] if len(sys.argv) > 1 else "data/calendar.pkl")
