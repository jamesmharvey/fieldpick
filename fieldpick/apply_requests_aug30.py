"""Apply the 2026-08-30 AA_07 / AAA_05 / AAA_02 schedule requests to the SOLVED
calendar in place -- same-day matchup swaps only, no re-solve, so every prior
hand-tweak (Majors_09 9/13 early, AAA_06 Tepper 10/18 + off 10/25, the SF RPD
field change, the Coach17 9/27 swap) is preserved.

Each swap trades the two teams (Home/Away + names) between two slots ON THE SAME
DAY. That keeps every opponent pairing and every home/away count intact -- only
the field+time of the moved games change. Requests:

  1. AA_07 -> a 9:00 game on 10/18  (swap into the 09:00 Potrero AA slot; AA_01/
     AA_09 -> AA_07's old 14:00 Sunset slot). All four teams conflict-free.
  2. AAA_05 -> the 08:30 Tepper game on 9/13 (their only Tepper game all season).
     Displaces AAA_04/AAA_10 to 14:00 Parkside. Creates two coach overlaps
     (AAA_05/LowerFarm_08 Coach02, AAA_05/TeeBall_04 Coach06) -- the configured exception permits
     them for this one game. Majors_09's protected 9/13 early game is untouched.
  3. AAA_02 -> 08:30 Tepper on 10/11 AND 11/08 (their only Tepper games). AAA_02's
     coach (Coach11) also has UpperFarm_06 at 08:00 Fort Scott, which would overlap;
     so each week UpperFarm_06 is moved to the (newly-freed) 12:00 Aptos Upper Farm
     slot -- Coach11 then goes Tepper(->11:30) then Aptos(12:00), no overlap.
     Weeks + opponents chosen so the final AAA Tepper spread is all 1-2 (no 0s/3s).

NOT done: AA_07 -> 9:00 on 11/1. Infeasible by clean swap -- the only 9:00 AA slot
is AA_11 vs AA_10, and (a) moving AA_07's opponent AA_02 to 9:00 overlaps TeeBall_05
(coach Coach14) and (b) AA_11 is pinned to 9:00 because its coach (Coach08)
has Majors_04 at 12:00-15:00. No change is applied.

Dry-run by default; --apply writes data/calendar.pkl. Then: checks.py + the tepper
analysis, then publish (publish.py + analysis.py) once approved.
Usage: python fieldpick/apply_requests_aug30.py [--apply]
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")

# each swap: date + two slots (Full_Field, Start); expect_a / expect_b are the
# team-code SETS each slot must currently hold (safety assertion before swapping).
SWAPS = [
    {"label": "AA_07 -> 09:00 on 10/18",
     "date": "2026-10-18",
     "a": ("Sunset Rec - Diamond", "14:00"), "expect_a": {"AA_10", "AA_07"},
     "b": ("Potrero - D2", "09:00"), "expect_b": {"AA_01", "AA_09"}},

    {"label": "AAA_05 -> 08:30 Tepper on 9/13",
     "date": "2026-09-13",
     "a": ("Parkside - Field 1", "14:00"), "expect_a": {"AAA_11", "AAA_05"},
     "b": ("Tepper - Field 1", "08:30"), "expect_b": {"AAA_04", "AAA_10"}},

    # --- AAA_02 Tepper (10/11 + 11/08): DISABLED because it introduces overlaps. ---
    # Surgical path is blocked by a 4-deep coach cascade: AAA_02(Coach11)=UF_06,
    # UF_06(Coach03)=AA_12, AA_12(Coach09)=Majors_01. Freeing AAA_02 needs UF_06 off
    # 08:00 Fort Scott -> 12:00 Aptos, which time-OVERLAPS AA_12 (Coach03, plays 14:00
    # every week). AA_12 can't dodge to 09:00 because Majors_01 (Coach09) is pinned at
    # 09:00-12:00 every week. So the only surgical AAA_02 Tepper leaves an accepted
    # AA_12/UF_06 overlap on each chosen week. Re-enabling requires allowing that overlap:
    # {"label": "AAA_02 -> 08:30 Tepper 10/11 (AAA)", "date": "2026-10-11",
    #  "a": ("Rossi - Field 2","12:00"), "expect_a": {"AAA_02","AAA_09"},
    #  "b": ("Tepper - Field 1","08:30"), "expect_b": {"AAA_11","AAA_07"}},
    # {"label": "UpperFarm_06 -> 12:00 Aptos 10/11", "date": "2026-10-11",
    #  "a": ("Fort Scott - North Diamond","08:00"), "expect_a": {"UpperFarm_06","UpperFarm_05"},
    #  "b": ("Aptos - Field 1","12:00"), "expect_b": {"UpperFarm_02","UpperFarm_07"}},
    # {"label": "AAA_02 -> 08:30 Tepper 11/08 (AAA)", "date": "2026-11-08",
    #  "a": ("Rossi - Field 2","12:00"), "expect_a": {"AAA_02","AAA_01"},
    #  "b": ("Tepper - Field 1","08:30"), "expect_b": {"AAA_09","AAA_08"}},
    # {"label": "UpperFarm_06 -> 12:00 Aptos 11/08", "date": "2026-11-08",
    #  "a": ("Fort Scott - North Diamond","08:00"), "expect_a": {"UpperFarm_06","UpperFarm_03"},
    #  "b": ("Aptos - Field 1","12:00"), "expect_b": {"UpperFarm_07","UpperFarm_05"}},
]


def slot_mask(c, date, field, start):
    return (c["Date"].astype(str).str.startswith(date) & (c["Full_Field"] == field) & (c["Start"] == start))


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    for sw in SWAPS:
        am = slot_mask(c, sw["date"], *sw["a"])
        bm = slot_mask(c, sw["date"], *sw["b"])
        ai, bi = c.index[am], c.index[bm]
        assert len(ai) == 1 and len(bi) == 1, f"{sw['label']}: matched {len(ai)}/{len(bi)} rows (need 1/1)"
        ai, bi = ai[0], bi[0]
        got_a = {c.at[ai, "Home_Team"], c.at[ai, "Away_Team"]}
        got_b = {c.at[bi, "Home_Team"], c.at[bi, "Away_Team"]}
        assert got_a == sw["expect_a"], f"{sw['label']}: slot A has {got_a}, expected {sw['expect_a']}"
        assert got_b == sw["expect_b"], f"{sw['label']}: slot B has {got_b}, expected {sw['expect_b']}"
        print(f"{sw['label']}")
        print(f"    {sw['date']} {sw['a'][1]}@{sw['a'][0]:24} {c.at[ai,'Home_Team']} v {c.at[ai,'Away_Team']}")
        print(f"                 <-> {sw['b'][1]}@{sw['b'][0]:24} {c.at[bi,'Home_Team']} v {c.at[bi,'Away_Team']}")
        for col in SWAP_COLS:
            c.at[ai, col], c.at[bi, col] = c.at[bi, col], c.at[ai, col]

    if apply:
        save_frame(c, "calendar.pkl")
        print("\napplied -> data/calendar.pkl  (next: checks.py + inspect_aaa_tepper.py, then publish)")
    else:
        print("\n(dry run; rerun with --apply to write data/calendar.pkl)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
