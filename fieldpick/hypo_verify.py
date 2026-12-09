"""Validate the Laurel Hill hypothetical (data/calendar_laurelhill_hypo.pkl) end to end:
structure, coach overlaps (expect ONLY the 2 accepted AAA_05 week-1s), the 8 delivered
league requests, the Jr/Sr field preference, Tepper balance, key schedules, and churn vs
the published calendar. Read-only.
"""
import sys
from collections import Counter, defaultdict

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402
import inputs  # noqa: E402

c = load_frame("data/calendar_laurelhill_hypo.pkl")
pub = load_frame("data/calendar.pkl")
g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]
bad = 0


def mins(x):
    return int(x[:2]) * 60 + int(x[3:5])


print("== structure ==")
for div in ("Tee Ball", "Lower Farm", "Upper Farm", "Rookie", "Minors AAA", "Minors AA",
            "Majors", "Juniors", "Seniors"):
    dg = g[g["Division"] == div]
    teams = sorted(set(dg["Home_Team"]) | set(dg["Away_Team"]))
    ok = True
    for t in teams:
        n = ((dg["Home_Team"] == t) | (dg["Away_Team"] == t)).sum()
        h = (dg["Home_Team"] == t).sum()
        opp = Counter(r["Away_Team"] if r["Home_Team"] == t else r["Home_Team"]
                      for _, r in dg.iterrows() if t in (r["Home_Team"], r["Away_Team"]))
        maxopp = 3 if div in ("Juniors", "Seniors") else 1   # 4-team round robin meets 3x
        if n != 9 or abs(h - (n - h)) > 1 or (opp and opp.most_common(1)[0][1] > maxopp):
            print(f"  {div} {t}: games={n} H={h}/A={n-h} maxopp={opp.most_common(1)[0][1]}")
            ok = False
            bad += 1
    print(f"  {div:12} teams={len(teams)} {'OK' if ok else 'FAIL'}")

print("== coach overlaps (expect only AAA_05 week 1 x2) ==")
def games_of(t):
    m = (g["Home_Team"] == t) | (g["Away_Team"] == t)
    return {r["Week_Name"]: (mins(r["Start"]), mins(r["End"])) for _, r in g[m].iterrows()}
n_ov = 0
for a, b in inputs.COACH_CONFLICTS:
    ga, gb = games_of(a), games_of(b)
    wks = [int(w.split()[-1]) for w in ga
           if w in gb and ga[w][0] < gb[w][1] and gb[w][0] < ga[w][1]]
    if wks:
        n_ov += len(wks)
        tag = "accepted" if a == "AAA_05" else "UNEXPECTED"
        print(f"  {a}/{b}: weeks {sorted(wks)}  [{tag}]")
        if a != "AAA_05":
            bad += len(wks)
print(f"  total: {n_ov}")

print("== the 8 delivered requests ==")
def game(team, date):
    m = (g["Date"].astype(str).str.startswith(date)) & ((g["Home_Team"] == team) | (g["Away_Team"] == team))
    r = g[m]
    return None if r.empty else r.iloc[0]
reqs = [
    ("Majors_09 9/13 @09:00", lambda: game("Majors_09", "2026-09-13")["Start"] == "09:00"),
    ("AAA_06 10/18 Tepper", lambda: "Tepper" in game("AAA_06", "2026-10-18")["Full_Field"]),
    ("AAA_06 10/25 not Tepper", lambda: "Tepper" not in game("AAA_06", "2026-10-25")["Full_Field"]),
    ("AAA_05 9/13 8:30 Tepper", lambda: "Tepper" in game("AAA_05", "2026-09-13")["Full_Field"]),
    ("AAA_02 has Tepper", lambda: any("Tepper" in r["Full_Field"] for _, r in g.iterrows()
                                      if "AAA_02" in (r["Home_Team"], r["Away_Team"]))),
    ("AA_07 10/18 morning", lambda: mins(game("AA_07", "2026-10-18")["Start"]) <= mins("11:30")),
    ("AA_07 11/1 @09:00", lambda: game("AA_07", "2026-11-01")["Start"] == "09:00"),
    ("AA_05 9/27 @14:00", lambda: game("AA_05", "2026-09-27")["Start"] == "14:00"),
]
for name, fn in reqs:
    ok = fn()
    bad += 0 if ok else 1
    print(f"  [{'OK' if ok else 'FAIL'}] {name}")

print("== Jr/Sr field preference (Jr->D2, Sr->F1) ==")
js = g[g["Intended_Division"].astype(str).str.contains("Juniors/Seniors", na=False)]
wrong = sum(1 for _, r in js.iterrows()
            if (str(r["Home_Team"]).startswith("Juniors") and "Field 1" in r["Full_Field"])
            or (str(r["Home_Team"]).startswith("Seniors") and "D2" in r["Full_Field"]))
print(f"  games on non-preferred field: {wrong} of {len(js)}")

print("== Tepper balance (AA re-solved) ==")
tc = defaultdict(int)
for _, r in g.iterrows():
    if "Tepper" in str(r["Full_Field"]):
        tc[r["Home_Team"]] += 1
        tc[r["Away_Team"]] += 1
for pre in ("AAA_", "AA_", "Majors_"):
    out = [f"{t}={n}" for t, n in sorted(tc.items()) if t.startswith(pre) and not 1 <= n <= 2]
    out = [o for o in out if o != "Majors_07=3"]          # pre-existing field-count exception
    print(f"  {pre} outside 1-2: {out or 'none'} (Majors_07=3 accepted)" if pre=="Majors_" else f"  {pre} outside 1-2: {out or 'none'}")

print("== key schedules ==")
for t in ("LowerFarm_01", "Seniors_04", "Seniors_03", "TeeBall_09"):
    m = (g["Home_Team"] == t) | (g["Away_Team"] == t)
    row = " ".join(f"w{int(r['Week_Name'].split()[-1])}:{r['Start'][:5]}"
                   for _, r in g[m].sort_values("Date").iterrows())
    print(f"  {t:13} {row}")

print("== churn vs published ==")
key = lambda f: {(str(r["Date"])[:10], r["Start"], r["Full_Field"]): (r["Home_Team"], r["Away_Team"])
                 for _, r in f[f["Home_Team"].notna() & (f["Home_Team"] != "")].iterrows()}
kc, kb = key(c), key(pub)
moved = [k for k in kc if kc[k] != kb.get(k)]
bydiv = Counter()
for _, r in g.iterrows():
    if (str(r["Date"])[:10], r["Start"], r["Full_Field"]) in moved:
        bydiv[r["Intended_Division"]] += 1
print(f"  slots differing from published: {len(moved)}")
for d, n in sorted(bydiv.items(), key=lambda x: -x[1]):
    print(f"    {d}: {n}")

print(f"\n{'HYPOTHETICAL VALID' if bad == 0 else f'{bad} PROBLEMS'}")
sys.exit(1 if bad else 0)
