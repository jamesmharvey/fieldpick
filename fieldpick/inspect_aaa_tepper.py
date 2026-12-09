"""Read-only: AAA Tepper landscape for the AAA_05 + AAA_02 Tepper requests (2026-08-30).

AAA gets the 08:30 Tepper slot each Sunday. Shows per-AAA-team Tepper counts, the
full 08:30-Tepper-by-week list, AAA_02 + UpperFarm_06 schedules (they share coach
Coach11), and the Upper Farm Aptos 12:00 slots (the field change that may free AAA_02).
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402

c = load_frame(sys.argv[1] if len(sys.argv) > 1 else "data/calendar.pkl")


def d(x):
    return str(x)[:10]


# AAA Tepper counts
aaa = c[c["Division"].astype(str).str.contains("AAA", na=False)]
tep = aaa[aaa["Full_Field"].astype(str).str.contains("Tepper", na=False)]
from collections import Counter
cnt = Counter()
for _, r in tep.iterrows():
    for t in (r["Home_Team"], r["Away_Team"]):
        if t and str(t) != "nan":
            cnt[t] += 1
print("=== AAA Tepper appearances per team (all Sundays) ===")
allteams = sorted({t for _, r in aaa.iterrows() for t in (r["Home_Team"], r["Away_Team"]) if t and str(t) != "nan"})
for t in allteams:
    print(f"  {t}: {cnt.get(t,0)}")
print(f"  total Tepper AAA slots: {len(tep)} (x2 teams = {2*len(tep)} appearances)\n")

print("=== 08:30 Tepper by week (the AAA morning Tepper slot) ===")
for _, r in c[(c["Start"] == "08:30") & c["Full_Field"].astype(str).str.contains("Tepper", na=False)].sort_values("Date").iterrows():
    print(f"  {d(r['Date'])}  {r['Home_Team']} vs {r['Away_Team']}  [{r['Division']}]")
print()


def sched(team):
    m = ((c["Home_Team"] == team) | (c["Away_Team"] == team))
    print(f"=== {team} ===")
    for _, r in c[m].sort_values("Date").iterrows():
        opp = r["Away_Team"] if r["Home_Team"] == team else r["Home_Team"]
        print(f"  {d(r['Date'])} {r['Start']}-{r['End']}  {r['Full_Field']:24} vs {opp}")
    print()


sched("AAA_02")
sched("UpperFarm_06")

print("=== Upper Farm Aptos 12:00 slots (the field-change slot) ===")
for _, r in c[(c["Start"] == "12:00") & c["Full_Field"].astype(str).str.contains("Aptos", na=False)].sort_values("Date").iterrows():
    who = f"{r['Home_Team']} vs {r['Away_Team']}" if (r["Home_Team"] and str(r["Home_Team"]) != "nan") else "(empty)"
    print(f"  {d(r['Date'])} {r['Start']}-{r['End']} {r['Full_Field']} {who} [{r['Division']}]")
