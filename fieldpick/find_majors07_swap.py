"""Find a valid TEAM-position swap to drop Majors_07 from 3 Tepper games to 2, moving the
freed Tepper slot to a team currently at 1 (Majors_03/05/09). A matchup swap won't work
(the only both-at-1 alt is week 5, whose Tepper game is Majors_01 v Majors_07 and Majors_01
is pinned to 14:30 for the AAA_02 cascade). So we swap Majors_07 with a <=1 team Y: Y takes
Majors_07's spot in the Tepper game (playing partner P), Majors_07 takes Y's spot (playing
Q). Validates: Y<=1 Tepper, no repeat opponents (Majors is single round-robin), every Majors
team still 1-2 Tepper + H/A within 1, and no NEW coach overlap. Read-only; prints valid swaps.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402
import inputs  # noqa: E402
from collections import defaultdict  # noqa: E402

c = load_frame("data/calendar.pkl")
MJ = [f"Majors_{i:02d}" for i in range(1, 11)]


def mins(x):
    return int(x[:2]) * 60 + int(x[3:5])


def tepper_counts(df):
    tc = defaultdict(int)
    for _, r in df.iterrows():
        if "Tepper" in str(r["Full_Field"]) and r["Home_Team"]:
            tc[r["Home_Team"]] += 1
            tc[r["Away_Team"]] += 1
    return tc


def opponents(df, t):
    m = (df["Home_Team"] == t) | (df["Away_Team"] == t)
    return [r["Away_Team"] if r["Home_Team"] == t else r["Home_Team"] for _, r in df[m].iterrows()]


def ha(df, t):
    h = ((df["Home_Team"] == t)).sum()
    a = ((df["Away_Team"] == t)).sum()
    return h, a


def coach_overlaps(df):
    def games(t):
        m = (df["Home_Team"] == t) | (df["Away_Team"] == t)
        return {r["Week_Name"]: (mins(r["Start"]), mins(r["End"])) for _, r in df[m].iterrows()}
    tot = 0
    for a, b in inputs.COACH_CONFLICTS:
        ga, gb = games(a), games(b)
        for wk in ga:
            if wk in gb:
                (s1, e1), (s2, e2) = ga[wk], gb[wk]
                if s1 < e2 and s2 < e1:
                    tot += 1
    return tot


base_overlaps = coach_overlaps(c)
tc0 = tepper_counts(c)
m07 = c[((c["Home_Team"] == "Majors_07") | (c["Away_Team"] == "Majors_07"))
        & (c["Full_Field"].astype(str).str.contains("Tepper"))]

for _, tep in m07.iterrows():
    d = str(tep["Date"])[:10]
    P = tep["Away_Team"] if tep["Home_Team"] == "Majors_07" else tep["Home_Team"]
    ti = tep.name
    alts = c[(c["Date"].astype(str).str.startswith(d)) & (c["Intended_Division"] == "Majors")
             & (~c["Full_Field"].astype(str).str.contains("Tepper"))]
    for _, alt in alts.iterrows():
        for Y in (alt["Home_Team"], alt["Away_Team"]):
            if tc0[Y] > 1:
                continue
            Q = alt["Away_Team"] if alt["Home_Team"] == Y else alt["Home_Team"]
            yi = alt.name
            # simulate: swap Majors_07 <-> Y in the two rows (keep home/away positions)
            t = c.copy()
            for col in ("Home_Team", "Away_Team"):
                if t.at[ti, col] == "Majors_07":
                    t.at[ti, col] = Y
                if t.at[yi, col] == Y:
                    t.at[yi, col] = "Majors_07"
            t["Home_Team_Name"] = t["Home_Team"]
            t["Away_Team_Name"] = t["Away_Team"]
            # checks
            tc = tepper_counts(t)
            tep_ok = all(1 <= tc[m] <= 2 for m in MJ)
            rr_ok = (len(opponents(t, P)) == len(set(opponents(t, P)))
                     and len(opponents(t, "Majors_07")) == len(set(opponents(t, "Majors_07")))
                     and len(opponents(t, Y)) == len(set(opponents(t, Y)))
                     and len(opponents(t, Q)) == len(set(opponents(t, Q))))
            ha_ok = all(abs(ha(t, m)[0] - ha(t, m)[1]) <= 1 for m in MJ)
            ov = coach_overlaps(t)
            verdict = "VALID" if (tep_ok and rr_ok and ha_ok and ov <= base_overlaps) else "no"
            print(f"  [{verdict}] {d} Majors_07<->{Y} (P={P} plays {Y}@Tep; MJ07 plays {Q}) | "
                  f"tep={tep_ok} rr={rr_ok} ha={ha_ok} ov={ov}(base {base_overlaps})")
print("done")
