"""Read-only inspection for the AA_07 / AAA_05 schedule-change requests (2026-08-30).

Dumps: AA_07 and AAA_05 full schedules; the 9/13 Tepper slots + all AAA/AA games
that day; and the 10/18 + 11/1 AA-division games with their start times (swap
candidates). Run: python fieldpick/inspect_requests.py [data/calendar.pkl]
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else "data/calendar.pkl"
c = load_frame(path)
print(f"loaded {path}: {len(c)} rows; cols = {list(c.columns)}\n")


def d(x):
    return str(x)[:10]


def games_for_team(code):
    m = ((c["Home_Team"] == code) | (c["Away_Team"] == code))
    g = c[m].sort_values("Date")
    print(f"=== {code}: {len(g)} games ===")
    for _, r in g.iterrows():
        opp = r["Away_Team"] if r["Home_Team"] == code else r["Home_Team"]
        ha = "H" if r["Home_Team"] == code else "A"
        print(f"  {d(r['Date'])} {r['Start']}-{r['End']}  {r['Full_Field']:22} {ha} vs {opp}  [{r['Division']}]")
    print()


def games_on_date_div(date_prefix, div_contains):
    m = c["Date"].astype(str).str.startswith(date_prefix) & c["Division"].astype(str).str.contains(div_contains, case=False, na=False)
    g = c[m & c["Home_Team"].notna() & (c["Home_Team"] != "")].sort_values(["Start", "Full_Field"])
    print(f"=== {date_prefix} games in division~'{div_contains}': {len(g)} ===")
    for _, r in g.iterrows():
        print(f"  {r['Start']}-{r['End']}  {r['Full_Field']:22} {r['Home_Team']} vs {r['Away_Team']}  [{r['Division']}]")
    print()


def tepper_on_date(date_prefix):
    m = c["Date"].astype(str).str.startswith(date_prefix) & c["Full_Field"].astype(str).str.contains("Tepper", case=False, na=False)
    g = c[m].sort_values("Start")
    print(f"=== {date_prefix} ALL Tepper slots: {len(g)} ===")
    for _, r in g.iterrows():
        who = f"{r['Home_Team']} vs {r['Away_Team']}" if (r["Home_Team"] and str(r["Home_Team"]) != "nan") else "(empty)"
        print(f"  {r['Start']}-{r['End']}  {r['Full_Field']:22} {who}  [{r['Division']}]")
    print()


games_for_team("AA_07")
games_for_team("AAA_05")
tepper_on_date("2026-09-13")
games_on_date_div("2026-09-13", "AAA")
games_on_date_div("2026-10-18", "AA")   # note: 'AA' substring also matches AAA; filter below
games_on_date_div("2026-11-01", "AA")
