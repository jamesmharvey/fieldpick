"""Test the six-coach cascade for AAA_02's Tepper game on 10/11 (plus the 2
confirmed clean wins). Same-day matchup swaps. Run checks.py after to see whether
the dragged opponents introduce new coach overlaps beyond the accepted AAA_05 two.

Cascade (10/11): AAA_02->8:30 Tepper, UF_06->12:00 Aptos, AA_12->9:00 Potrero,
Majors_01->14:30 Tepper, AA_08->11:00 Balboa. TeeBall_03 already 9:00 (no move).
Dry-run default; --apply writes data/calendar.pkl.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

SWAP_COLS = ("Home_Team", "Away_Team", "Home_Team_Name", "Away_Team_Name")

SWAPS = [
    # --- confirmed clean wins ---
    {"label": "AA_07 -> 09:00 on 10/18", "date": "2026-10-18",
     "a": ("Sunset Rec - Diamond", "14:00"), "expect_a": {"AA_10", "AA_07"},
     "b": ("Potrero - D2", "09:00"), "expect_b": {"AA_01", "AA_09"}},
    {"label": "AAA_05 -> 08:30 Tepper on 9/13", "date": "2026-09-13",
     "a": ("Parkside - Field 1", "14:00"), "expect_a": {"AAA_11", "AAA_05"},
     "b": ("Tepper - Field 1", "08:30"), "expect_b": {"AAA_04", "AAA_10"}},
    # --- 10/11 cascade for AAA_02 Tepper ---
    {"label": "AAA_02 -> 8:30 Tepper 10/11", "date": "2026-10-11",
     "a": ("Rossi - Field 2", "12:00"), "expect_a": {"AAA_02", "AAA_09"},
     "b": ("Tepper - Field 1", "08:30"), "expect_b": {"AAA_11", "AAA_07"}},
    {"label": "UF_06 -> 12:00 Aptos 10/11", "date": "2026-10-11",
     "a": ("Fort Scott - North Diamond", "08:00"), "expect_a": {"UpperFarm_06", "UpperFarm_05"},
     "b": ("Aptos - Field 1", "12:00"), "expect_b": {"UpperFarm_02", "UpperFarm_07"}},
    {"label": "AA_12 -> 9:00 Potrero 10/11", "date": "2026-10-11",
     "a": ("Sunset Rec - Diamond", "14:00"), "expect_a": {"AA_12", "AA_06"},
     "b": ("Potrero - D2", "09:00"), "expect_b": {"AA_05", "AA_09"}},
    {"label": "Majors_01 -> 14:30 Tepper 10/11", "date": "2026-10-11",
     "a": ("Balboa - D1", "09:00"), "expect_a": {"Majors_01", "Majors_07"},
     "b": ("Tepper - Field 1", "14:30"), "expect_b": {"Majors_05", "Majors_03"}},
    {"label": "AA_08 -> 11:00 Balboa 10/11", "date": "2026-10-11",
     "a": ("Junipero Serra - Field 1", "14:00"), "expect_a": {"AA_08", "AA_07"},
     "b": ("Balboa - D2", "11:00"), "expect_b": {"AA_04", "AA_10"}},
]


def slot_mask(c, date, field, start):
    return (c["Date"].astype(str).str.startswith(date) & (c["Full_Field"] == field) & (c["Start"] == start))


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    for sw in SWAPS:
        am = slot_mask(c, sw["date"], *sw["a"]); bm = slot_mask(c, sw["date"], *sw["b"])
        ai, bi = c.index[am], c.index[bm]
        assert len(ai) == 1 and len(bi) == 1, f"{sw['label']}: matched {len(ai)}/{len(bi)}"
        ai, bi = ai[0], bi[0]
        ga = {c.at[ai, "Home_Team"], c.at[ai, "Away_Team"]}; gb = {c.at[bi, "Home_Team"], c.at[bi, "Away_Team"]}
        assert ga == sw["expect_a"], f"{sw['label']}: A has {ga} != {sw['expect_a']}"
        assert gb == sw["expect_b"], f"{sw['label']}: B has {gb} != {sw['expect_b']}"
        print(f"{sw['label']}: {c.at[ai,'Home_Team']}v{c.at[ai,'Away_Team']} @{sw['a'][1]} <-> {c.at[bi,'Home_Team']}v{c.at[bi,'Away_Team']} @{sw['b'][1]}")
        for col in SWAP_COLS:
            c.at[ai, col], c.at[bi, col] = c.at[bi, col], c.at[ai, col]
    if apply:
        save_frame(c, "calendar.pkl"); print("\napplied -> data/calendar.pkl")
    else:
        print("\n(dry run)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
