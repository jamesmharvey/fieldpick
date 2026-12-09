#!/usr/bin/env python3
"""Count scheduled games per season/division from the SportsConnect upload CSVs.

Inputs are the root `sportsConnect*.csv` files (schedule-upload format:
SortOrder,RoundNo,HomeTeam,AwayTeam,MatchDate,StartTime,EndTime,Location,Field —
some older files use the export format with Away/Home Team and Date columns).
For each file: rows (= games), distinct teams, date span, and which family it
belongs to (spring regular / spring playoff-knockout / fall / season record).
Read-only; prints a table. Run from the repo root.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def parse_date(s: str):
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            pass
    return None


def read(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return 0, set(), None, None, []
    cols = {c.lower().replace(" ", ""): c for c in rows[0]}
    home = cols.get("hometeam"); away = cols.get("awayteam")
    date = cols.get("matchdate") or cols.get("date")
    teams, dates = set(), []
    for r in rows:
        for c in (home, away):
            if c and (r.get(c) or "").strip():
                teams.add(r[c].strip())
        d = parse_date(r.get(date, "")) if date else None
        if d:
            dates.append(d)
    return len(rows), teams, (min(dates) if dates else None), (max(dates) if dates else None), list(rows[0].keys())


def family(name: str) -> str:
    if name.startswith("sportsConnect_Fall_"):
        return "fall"
    if name.startswith("sportsConnect_Playoff_") or name.startswith("sportsConnect_Knockout_"):
        return "spring-postseason"
    if name in ("sportsConnect.csv", "sportsConnect_Regular.csv"):
        return "record"
    return "spring-regular"


def main() -> int:
    files = sorted(ROOT.glob("sportsConnect*.csv"))
    totals: dict[str, int] = {}
    print(f"{'file':<38} {'games':>5} {'teams':>5}  {'first':<10} {'last':<10}  family")
    for p in files:
        n, teams, lo, hi, hdr = read(p)
        fam = family(p.name)
        totals[fam] = totals.get(fam, 0) + n
        print(f"{p.name:<38} {n:>5} {len(teams):>5}  {str(lo or ''):<10} {str(hi or ''):<10}  {fam}")
    print()
    for k, v in sorted(totals.items()):
        print(f"  {k:<18} {v}")
    print("\nheaders:")
    seen = set()
    for p in files:
        hdr = tuple(read(p)[4])
        if hdr not in seen:
            seen.add(hdr)
            print(f"  {p.name}: {','.join(hdr)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
