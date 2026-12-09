"""Verify the re-solved calendar satisfies every league request/pin + report balance.
Run: python fieldpick/verify_resolve.py
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402
from collections import Counter  # noqa: E402

c = load_frame("data/calendar.pkl")


def slot(team, date):
    m = ((c["Home_Team"] == team) | (c["Away_Team"] == team)) & c["Date"].astype(str).str.startswith(date)
    g = c[m]
    return None if len(g) == 0 else g.iloc[0]


def tepper_count(team):
    m = ((c["Home_Team"] == team) | (c["Away_Team"] == team)) & c["Full_Field"].astype(str).str.contains("Tepper", na=False)
    return int(m.sum())


print("=== REQUEST / PIN verification ===")
ok = True
checks = []
r = slot("Majors_09", "2026-09-13"); checks.append(("Majors_09 9/13 @ 09:00", r is not None and r["Start"] == "09:00", f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
r = slot("AAA_06", "2026-10-18"); checks.append(("AAA_06 10/18 @ Tepper", r is not None and "Tepper" in str(r["Full_Field"]), f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
r = slot("AAA_06", "2026-10-25"); checks.append(("AAA_06 10/25 NOT Tepper", r is not None and "Tepper" not in str(r["Full_Field"]), f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
r = slot("AAA_05", "2026-09-13"); checks.append(("AAA_05 9/13 @ Tepper", r is not None and "Tepper" in str(r["Full_Field"]), f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
tc = tepper_count("AAA_02"); checks.append(("AAA_02 >=1 Tepper", tc >= 1, f"{tc} Tepper games"))
r = slot("AA_07", "2026-10-18"); checks.append(("AA_07 10/18 morning (<=11:30)", r is not None and r["Start"] <= "11:30", f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
r = slot("AA_07", "2026-11-01"); checks.append(("AA_07 11/1 @ 09:00", r is not None and r["Start"] == "09:00", f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
r = slot("AA_05", "2026-09-27"); checks.append(("AA_05 (Coach17) 9/27 @ 14:00", r is not None and r["Start"] == "14:00", f"{r['Start']} {r['Full_Field']}" if r is not None else "MISSING"))
for label, passed, detail in checks:
    print(f"  [{'OK' if passed else 'FAIL'}] {label}: {detail}")
    ok &= passed

print("\n=== AAA Tepper balance (target 1-2 each; was AAA_02=0, AAA_05=0) ===")
aaa = c[c["Division"].astype(str).str.contains("AAA", na=False)]
tep = aaa[aaa["Full_Field"].astype(str).str.contains("Tepper", na=False)]
cnt = Counter()
for _, r in tep.iterrows():
    for t in (r["Home_Team"], r["Away_Team"]):
        if t and str(t) != "nan":
            cnt[t] += 1
row = {f"AAA_{i:02d}": cnt.get(f"AAA_{i:02d}", 0) for i in range(1, 13)}
print("  " + "  ".join(f"{k}={v}" for k, v in row.items()))
bad = [k for k, v in row.items() if v not in (1, 2)]
print(f"  outside 1-2: {bad if bad else 'none'}")

print("\n=== requested teams' full schedules ===")
for team in ["AA_07", "AAA_05", "AAA_02", "AA_05", "Majors_09", "AAA_06"]:
    m = ((c["Home_Team"] == team) | (c["Away_Team"] == team))
    print(f"  {team}:")
    for _, r in c[m].sort_values("Date").iterrows():
        opp = r["Away_Team"] if r["Home_Team"] == team else r["Home_Team"]
        ha = "H" if r["Home_Team"] == team else "A"
        print(f"     {str(r['Date'])[:10]} {r['Start']}-{r['End']} {r['Full_Field']:24} {ha} vs {opp}")

print(f"\n{'=== ALL REQUESTS SATISFIED ===' if ok else '=== SOME REQUESTS FAILED ==='}")
sys.exit(0 if ok else 1)
