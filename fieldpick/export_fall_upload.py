"""Fall 2026 SportsConnect schedule import CSVs — one per division, with REAL
SportsConnect team names.

The number->name mapping is derived from the upload format: SportsConnect now has
real team names with coaches assigned. Each coach's SC "Team Name" assignment is
matched (phone/email/alias-aware name) to their coach-roster row, whose team label
("Minors AA Team 6") carries the fieldpick number (AA_06). Votes are tallied per
division; the mapping must come out a clean bijection (every fieldpick code gets
exactly one SC team name and vice versa) or the division is reported and skipped.
SC team-name strings are used VERBATIM (three Majors teams lack the "SFLL" prefix,
Tee Ball has "Scranton Wilkes-Barre RailRiders", Upper Farm's "Bradenton  Marauders"
has a double space — the import must match SC exactly, so nothing is normalized).

Reads:  ../verifications/fall_2026/Volunteer_Details.csv (SC assignments)
        ../verifications/fall_2026/rosters/<Div>.csv     (numbered slots)
        ../verifications/name_aliases.csv                (verified aliases)
        data/calendar.pkl                                 (the published schedule)
Writes: sportsConnect_Fall_<Div>.csv at the repo root (spring upload format:
        SortOrder,RoundNo,HomeTeam,AwayTeam,MatchDate,StartTime,EndTime,Location,Field)

Run from the repo root: python fieldpick/export_fall_upload.py [--write]
(default prints the mapping evidence + a sample without writing).
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "fieldpick")
from frametools import load_frame  # noqa: E402

VERIF = Path(__file__).resolve().parent.parent.parent / "verifications"
sys.path.insert(0, str(VERIF))
from build_fall_import import norm_name, norm_phone  # noqa: E402
from coach_roster_status import load_aliases, load_roster  # noqa: E402

SC_CSV = VERIF / "fall_2026" / "Volunteer_Details.csv"
ROSTERS = VERIF / "fall_2026" / "rosters"

# calendar Division -> (SC division prefix, roster file stem, code prefix, output stem)
DIVS = {
    "Tee Ball":   ("Tee Ball - Little League Baseball", "Tee_Ball", "TeeBall", "Tee_Ball"),
    "Lower Farm": ("Lower Farm - Coach Pitch", "Lower_Farm", "LowerFarm", "Lower_Farm"),
    "Upper Farm": ("Upper Farm - Coach Pitch", "Upper_Farm", "UpperFarm", "Upper_Farm"),
    "Rookie":     ("Rookie - Player Pitch", "Rookie", "Rookie", "Rookie"),
    "Minors AAA": ("AAA Minors - Player Pitch", "Minors_AAA_A3", "AAA", "AAA"),
    "Minors AA":  ("AA Minors - Player Pitch", "Minors_AA_A2", "AA", "AA"),
    "Majors":     ("Majors - Player Pitch", "Majors", "Majors", "Majors"),
    "Juniors":    ("Juniors - Big Field", "Juniors", "Juniors", "Juniors"),
    "Seniors":    ("Seniors - Big Field", "Seniors", "Seniors", "Seniors"),
}
COACH_ROLES = {"team manager", "assistant coach", "head coach"}

# SportsConnect "Locations & Fields" catalog (tabid=1422074, read 2026-09-02) — the
# import matches these EXACTLY, so calendar location/field names are renamed to the
# catalog spelling and every emitted pair is validated against it before writing.
SC_CATALOG = {
    "Aptos": {"Field 1"},
    "Balboa Park": {"D1", "D2", "Sunberg", "Sweeney"},
    "Big Rec": {"Graham", "Nealon"},
    "Christopher Park": {"Field 1"},
    "Crocker Amazon": {"D1", "D2"},
    "Eureka Valley": {"Field 1"},
    "Fort Scott": {"North Diamond", "South Diamond"},
    "Holly Park": {"Field 1"},
    "Jackson": {"Diamond 1", "Diamond 2"},
    "Junipero Serra": {"Diamond", "Field 1"},
    "Ketcham": {"Field 1"},
    "Kimbell": {"Diamond 1", "Diamond 2", "Diamond 3"},
    "Larsen": {"Field 1"},
    "Laurel Hill": {"Field 1"},
    "Moscone": {"D2", "D4", "Hennessey"},
    "Palega": {"Field 1", "Field 2"},
    "Parkside": {"Field 1"},
    "Paul Goode": {"Main", "Practice"},
    "Potrero Hill": {"Diamond 1", "Diamond 2"},
    "Presidio Wall": {"Field 1"},
    "Riordan": {"Field 1"},
    "Rossi": {"Field 1", "Field 2"},
    "South Sunset": {"Diamond 1", "Diamond 2"},
    "Sunset Rec": {"Diamond", "Grass Area #3A-far cntrfield"},
    "TBA": {"Field 1"},
    "Tepper": {"Field 1"},
    "Upper Noe": {"Field 1"},
    "West Sunset": {"D2", "Field 1", "Field 3"},
}
LOCATION_RENAME = {"Balboa": "Balboa Park", "Jackson Park": "Jackson", "Potrero": "Potrero Hill"}
FIELD_RENAME = {("Potrero Hill", "D2"): "Diamond 2", ("Potrero Hill", "D1"): "Diamond 1"}


def sc_location_field(loc: str, field: str) -> tuple[str, str]:
    loc = LOCATION_RENAME.get(loc, loc)
    field = FIELD_RENAME.get((loc, field), field)
    return loc, field


def sc_assignments() -> dict[str, list[tuple[str, str, str, str]]]:
    """SC div prefix -> [(team_name, first, last, phone/email)] for assigned coaches."""
    out = defaultdict(list)
    with SC_CSV.open(newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if "Fall Ball 2026 SFLL" not in (r.get("Program Name") or ""):
                continue
            team = (r.get("Team Name") or "").strip()
            if not team or team.lower() == "unallocated":
                continue
            if (r.get("Volunteer Role") or "").strip().lower() not in COACH_ROLES:
                continue
            out[(r.get("Division Name") or "").strip()].append((
                team,
                (r.get("Volunteer First Name") or "").strip(),
                (r.get("Volunteer Last Name") or "").strip(),
                norm_phone(r.get("Volunteer Cellphone") or ""),
                (r.get("Volunteer Email Address") or "").strip().lower(),
            ))
    return out


def build_mapping():
    """{fieldpick code -> SC team name}, plus a printable evidence log."""
    aliases = load_aliases()
    sc = sc_assignments()
    mapping, problems = {}, []
    for cal_div, (sc_prefix, roster_stem, code_prefix, _out) in DIVS.items():
        sc_div = next((d for d in sc if d.startswith(sc_prefix)), None)
        roster = load_roster(ROSTERS / f"{roster_stem}.csv")
        # index roster people by phone/email/aliased name -> team number
        by_phone, by_email, by_name = {}, {}, {}
        for p in roster:
            m = re.search(r"Team (\d+)\s*$", p["team"] or "")
            if not m:
                continue
            n = int(m.group(1))
            if norm_phone(p["phone"]):
                by_phone[norm_phone(p["phone"])] = n
            if p["email"]:
                by_email[p["email"]] = n
            nm = norm_name(p["first"], p["last"])
            by_name[aliases.get(nm, nm)] = n
        votes = Counter()
        voters = defaultdict(list)
        for team, first, last, ph, em in sc.get(sc_div, []):
            nm = norm_name(first, last)
            n = by_phone.get(ph) or by_email.get(em) or by_name.get(aliases.get(nm, nm))
            if n:
                votes[(n, team)] += 1
                voters[(n, team)].append(f"{first} {last}")
        # resolve: for each number pick the top-voted team; require bijection
        div_map, used = {}, {}
        strays = []
        for (n, team), cnt in votes.most_common():
            if n in div_map or team in used:
                if div_map.get(n) != team and used.get(team) != n:
                    # a minority stray (fewer votes than both winners) is informational —
                    # likely one coach mis-assigned in SC; a TIE is a real problem.
                    win = min(votes[(n, div_map[n])] if n in div_map else 99,
                              votes[(used.get(team, -1), team)] if team in used else 99)
                    line = (f"{code_prefix}_{n:02d} ~ {team!r}: {cnt} vote(s) by "
                            f"{', '.join(voters[(n, team)])} (winner has {win})")
                    (problems if cnt >= win else strays).append(
                        f"{cal_div}: {'vote TIE ' if cnt >= win else 'stray vote '}{line}")
                continue
            div_map[n] = team
            used[team] = n
        for sline in strays:
            print(f"  note: {sline.split(': ', 1)[1]} — check that coach's SC team assignment")
        print(f"\n== {cal_div} ==")
        for n in sorted(div_map):
            cnt = votes[(n, div_map[n])]
            print(f"  {code_prefix}_{n:02d} -> {div_map[n]}   ({cnt} coach vote{'s' if cnt != 1 else ''})")
        all_sc_teams = {t for t, *_ in sc.get(sc_div, [])}
        unnamed = sorted(t for t in all_sc_teams if t not in used)
        for n, team in sorted(div_map.items()):
            mapping[f"{code_prefix}_{n:02d}"] = team
        missing = [n for n in range(1, 13) if f"{code_prefix}_{n:02d}" not in mapping
                   and n <= max(div_map or [0])]
        if unnamed:
            print(f"  UNMATCHED SC teams (no coach vote): {unnamed}")
        if missing:
            problems.append(f"{cal_div}: numbers with no mapping: {missing}; unmatched SC teams: {unnamed}")
    return mapping, problems


def main() -> int:
    write = "--write" in sys.argv
    mapping, problems = build_mapping()

    c = load_frame("data/calendar.pkl")
    g = c[c["Home_Team"].notna() & (c["Home_Team"] != "")].copy()
    codes = set(g["Home_Team"]) | set(g["Away_Team"])
    unmapped = sorted(codes - set(mapping))
    print(f"\ncalendar teams: {len(codes)}; mapped: {len(codes) - len(unmapped)}; unmapped: {unmapped or 'none'}")
    if problems:
        print("\nPROBLEMS:")
        for p in problems:
            print("  -", p)
    if unmapped or problems:
        print("\nNOT writing CSVs — resolve the above first.")
        return 1

    bad_pairs = sorted({sc_location_field(r["Location"], r["Field"]) for _, r in g.iterrows()
                        if sc_location_field(r["Location"], r["Field"])[1]
                        not in SC_CATALOG.get(sc_location_field(r["Location"], r["Field"])[0], set())})
    if bad_pairs:
        print("\nLocation/Field pairs NOT in the SC catalog (fix LOCATION/FIELD_RENAME):")
        for bp in bad_pairs:
            print("  ", bp)
        return 1
    g = g.sort_values(["Date", "Start", "Full_Field"]).reset_index(drop=True)
    sort_order = 0
    rows_by_div = defaultdict(list)
    for _, r in g.iterrows():
        sort_order += 1
        rows_by_div[r["Division"]].append({
            "SortOrder": sort_order, "RoundNo": int(r["Week_Number"]),
            "HomeTeam": mapping[r["Home_Team"]], "AwayTeam": mapping[r["Away_Team"]],
            "MatchDate": str(r["Date"])[:10], "StartTime": r["Start"], "EndTime": r["End"],
        } | dict(zip(("Location", "Field"), sc_location_field(r["Location"], r["Field"]))))
    for cal_div, (_p, _r, _c, out_stem) in DIVS.items():
        rows = rows_by_div.get(cal_div, [])
        path = Path(f"sportsConnect_Fall_{out_stem}.csv")
        print(f"  {path.name}: {len(rows)} games", "" if write else "(dry run)")
        if write and rows:
            with path.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["SortOrder", "RoundNo", "HomeTeam", "AwayTeam",
                                                  "MatchDate", "StartTime", "EndTime", "Location", "Field"])
                w.writeheader()
                w.writerows(rows)
    if not write:
        print("\n(dry run — pass --write to create the CSVs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
