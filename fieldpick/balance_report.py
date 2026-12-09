"""Report the schedule's balance quality from data/calendar.pkl (or a given pickle).

Three things the analysis-tab reviewers look at, summarized so a solve can be judged
without opening the sheet:

  * FIELD balance  — team x field cells outside their [floor, ceil] fair share, split
                     into non-exempt (should be ~0) vs coach-forced exempt teams.
  * EARLY-START    — each team's count of <=09:30 games vs its division fair share.
                     Afternoon-preference teams (inputs-level AFTERNOON_TEAMS) are
                     excluded from the peer fair share and reported separately — they
                     should come out LOW.
  * TEPPER h/a     — home vs away Tepper games within 1 (a hard constraint; flags any
                     team that violates it).

Usage: python fieldpick/balance_report.py [path/to/calendar.pkl]
"""

import math
import sys
from collections import Counter, defaultdict

sys.path.insert(0, "fieldpick")

from frametools import load_frame
import pulpFall as P

EARLY = P.EARLY_CUTOFF
PREF = P.AFTERNOON_TEAMS


def _mins(hhmm):
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def _exempt_by_division(teams_frame):
    """Recompute each division's exempt set the same way pulpFall does (group order
    matters: a team is exempt only if its shared-coach partner is in-group or already
    scheduled)."""
    def teams(dv):
        return list(teams_frame[teams_frame["Division"] == dv]["Team"])

    scheduled, gex = set(), {}
    for grp in P.SOLVE_PLAN:
        present = [t for d in grp for t in teams(d)]
        ex = P._exempt_teams(present, scheduled)
        for d in grp:
            gex[d] = ex
        scheduled |= set(present)
    jrsr = P._exempt_teams(teams("Juniors") + teams("Seniors"), scheduled)
    gex["Juniors"] = gex["Seniors"] = jrsr
    return gex


def report(path="data/calendar.pkl"):
    c = load_frame(path)
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]
    gex = _exempt_by_division(load_frame("data/teams.pkl"))

    order = ["Tee Ball", "Lower Farm", "Upper Farm", "Rookie",
             "Minors AAA", "Minors AA", "Majors", "Juniors", "Seniors"]

    # ---- field balance ----
    field_out = field_nonex = 0
    for div in order:
        key = "Division" if div in ("Juniors", "Seniors") else "Intended_Division"
        d = g[g[key] == div]
        tms = sorted(set(d["Home_Team"]) | set(d["Away_Team"]))
        nt = len(tms)
        slots = defaultdict(set)
        per = defaultdict(Counter)
        for _, r in d.iterrows():
            slots[r["Full_Field"]].add(r["Game_ID"])
            per[r["Home_Team"]][r["Full_Field"]] += 1
            per[r["Away_Team"]][r["Full_Field"]] += 1
        for f, sl in slots.items():
            fair = 2 * len(sl) / nt
            lo, hi = math.floor(fair), math.ceil(fair)
            for t in tms:
                if not (lo <= per[t][f] <= hi):
                    field_out += 1
                    if t not in gex[div]:
                        field_nonex += 1
    print(f"FIELD cells outside fair range: {field_out}/336  ({field_nonex} non-exempt)")

    # ---- early-start balance ----
    print("\nEARLY-START (<=09:30) per team vs peer fair share "
          "(afternoon-pref teams reported separately, should be LOW):")
    es_out = 0
    for div in ["Lower Farm", "Upper Farm", "Rookie", "Minors AAA", "Minors AA", "Majors"]:
        d = g[g["Intended_Division"] == div]
        tms = sorted(set(d["Home_Team"]) | set(d["Away_Team"]))
        es = Counter()
        early_ids = set()
        for _, r in d.iterrows():
            if _mins(r["Start"]) <= EARLY:
                es[r["Home_Team"]] += 1
                es[r["Away_Team"]] += 1
                early_ids.add(r["Game_ID"])
        peers = [t for t in tms if t not in PREF]
        fair = 2 * len(early_ids) / len(peers) if peers else 0
        lo, hi = math.floor(fair), math.ceil(fair)
        out = sum(1 for t in peers if not (lo <= es[t] <= hi))
        es_out += out
        ps = " ".join(f"{t}={es[t]}" for t in tms if t in PREF)
        print(f"  {div:<12} fair {lo}-{hi}: peers={sorted(es[t] for t in peers)} "
              f"({out} out){'  | pref ' + ps if ps else ''}")
    print(f"  early-start peer cells outside: {es_out}")

    # ---- Tepper home/away (hard: within 1) ----
    viol = []
    for div in order:
        key = "Division" if div in ("Juniors", "Seniors") else "Intended_Division"
        d = g[(g[key] == div) & (g["Full_Field"] == "Tepper - Field 1")]
        home = Counter(d["Home_Team"])
        away = Counter(d["Away_Team"])
        for t in set(home) | set(away):
            if abs(home[t] - away[t]) > 1:
                viol.append(f"{t} (H{home[t]}/A{away[t]})")
    print(f"\nTEPPER home/away within 1: {'OK' if not viol else 'VIOLATIONS: ' + ', '.join(viol)}")


if __name__ == "__main__":
    report(sys.argv[1] if len(sys.argv) > 1 else "data/calendar.pkl")
