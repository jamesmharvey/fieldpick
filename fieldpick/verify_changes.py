"""Verify a tweaked calendar: (1) diff vs the published baseline so ONLY the
intended slots changed, and (2) assert every protected date-based restriction
still holds. Run: python fieldpick/verify_changes.py [current.pkl] [baseline.pkl]
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402

cur = load_frame(sys.argv[1] if len(sys.argv) > 1 else "data/calendar.pkl")
base = load_frame(sys.argv[2] if len(sys.argv) > 2 else "data/calendar_published_fieldchange.pkl")

KEY = ["Date", "Start", "Full_Field"]
COLS = ["Home_Team", "Away_Team"]
cur2 = cur.set_index([cur["Date"].astype(str).str[:10], "Start", "Full_Field"])[COLS]
base2 = base.set_index([base["Date"].astype(str).str[:10], "Start", "Full_Field"])[COLS]

print("=== changed slots (baseline -> current) ===")
changed = 0
for k in cur2.index:
    if k in base2.index:
        cv = tuple(cur2.loc[k]) if cur2.loc[k].ndim == 1 else tuple(cur2.loc[k].iloc[0])
        bv = tuple(base2.loc[k]) if base2.loc[k].ndim == 1 else tuple(base2.loc[k].iloc[0])
        if cv != bv:
            changed += 1
            print(f"  {k[0]} {k[1]} {k[2]:24}  {bv[0]}v{bv[1]}  ->  {cv[0]}v{cv[1]}")
print(f"  total changed slots: {changed}\n")

print("=== protected date-based restrictions ===")


def one(frame, date, **filt):
    m = frame["Date"].astype(str).str.startswith(date)
    for col, val in filt.items():
        m &= (frame[col] == val)
    return frame[m]


def team_slot(frame, team, date):
    m = ((frame["Home_Team"] == team) | (frame["Away_Team"] == team)) & frame["Date"].astype(str).str.startswith(date)
    g = frame[m]
    return None if len(g) == 0 else g.iloc[0]

ok = True
# 1. Majors_09 early on 9/13
r = team_slot(cur, "Majors_09", "2026-09-13")
c1 = r is not None and r["Start"] == "09:00"
print(f"  [{'OK' if c1 else 'FAIL'}] Majors_09 9/13 early: {r['Start']}-{r['End']} {r['Full_Field']}")
ok &= c1
# 2. AAA_06 at Tepper on 10/18
r = team_slot(cur, "AAA_06", "2026-10-18")
c2 = r is not None and "Tepper" in str(r["Full_Field"])
print(f"  [{'OK' if c2 else 'FAIL'}] AAA_06 10/18 at Tepper: {r['Start']} {r['Full_Field']}")
ok &= c2
# 3. AAA_06 NOT at Tepper on 10/25
r = team_slot(cur, "AAA_06", "2026-10-25")
c3 = r is not None and "Tepper" not in str(r["Full_Field"])
print(f"  [{'OK' if c3 else 'FAIL'}] AAA_06 10/25 off Tepper: {r['Start']} {r['Full_Field']}")
ok &= c3
# 4. Coach17: latest 9/27 afternoon game (report; must match baseline since 9/27 untouched)
def latest_927(frame):
    g = frame[frame["Date"].astype(str).str.startswith("2026-09-27") & frame["Home_Team"].notna() & (frame["Home_Team"] != "")]
    g = g.sort_values("Start")
    return g.iloc[-1]
lc, lb = latest_927(cur), latest_927(base)
c4 = (lc["Start"], lc["Home_Team"], lc["Away_Team"], lc["Full_Field"]) == (lb["Start"], lb["Home_Team"], lb["Away_Team"], lb["Full_Field"])
print(f"  [{'OK' if c4 else 'FAIL'}] 9/27 latest game unchanged (Coach17): {lc['Start']} {lc['Full_Field']} {lc['Home_Team']}v{lc['Away_Team']}")
ok &= c4
# 5. Field change: no Minors AA games at Aptos; Upper Farm Aptos at 12:00 not 11:00
aa_aptos = len(cur[(cur["Division"] == "Minors AA") & cur["Full_Field"].astype(str).str.contains("Aptos", na=False)])
uf_aptos_11 = len(cur[(cur["Division"] == "Upper Farm") & cur["Full_Field"].astype(str).str.contains("Aptos", na=False) & (cur["Start"] == "11:00")])
c5 = (aa_aptos == 0) and (uf_aptos_11 == 0)
print(f"  [{'OK' if c5 else 'FAIL'}] field change: Minors AA @ Aptos={aa_aptos} (want 0), UpperFarm Aptos@11:00={uf_aptos_11} (want 0)")
ok &= c5

print(f"\n{'=== ALL PROTECTED RESTRICTIONS HOLD ===' if ok else '=== PROTECTED CHECK FAILED ==='}")
sys.exit(0 if ok else 1)
