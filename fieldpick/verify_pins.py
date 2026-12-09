"""Verify every PIN in inputs.py holds in data/calendar.pkl. For each pin, count the
team's ACTUAL games that fall in the slots the pin matches (same date/field/start/
start_max filters apply_pins uses) and check the count against the pin's op/n. Prints
PASS/FAIL per pin and a final tally. Read-only.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402
import inputs  # noqa: E402


def mins(x):
    return int(x[:2]) * 60 + int(x[3:5])


c = load_frame("data/calendar.pkl")
rows = c[c["Home_Team"].notna() & (c["Home_Team"] != "")]

ok = bad = 0
for pin in inputs.PINS:
    t = pin["team"]
    plays = rows[(rows["Home_Team"] == t) | (rows["Away_Team"] == t)]
    match = plays
    if "date" in pin:
        match = match[match["Date"].astype(str).str.startswith(pin["date"])]
    if "field" in pin:
        match = match[match["Full_Field"].astype(str).str.contains(pin["field"], regex=False)]
    if "start" in pin:
        match = match[match["Start"] == pin["start"]]
    if "start_max" in pin:
        match = match[match["Start"].map(mins) <= mins(pin["start_max"])]
    got = len(match)
    op, n = pin["op"], pin["n"]
    good = (got == n) if op == "==" else (got >= n) if op == ">=" else (got <= n)
    ok, bad = (ok + 1, bad) if good else (ok, bad + 1)
    where = pin.get("date", "season") + (" " + pin["field"] if "field" in pin else "") \
        + (" @" + pin["start"] if "start" in pin else "") \
        + (" <=" + pin["start_max"] if "start_max" in pin else "")
    print(f"  [{'PASS' if good else 'FAIL'}] {t:14} {where:28} need {op}{n}, got {got}"
          f"{'' if good else '   <-- ' + pin.get('why','')}")

print(f"\n{ok} pass, {bad} fail  ({len(inputs.PINS)} pins)")
sys.exit(1 if bad else 0)
