"""League preference (per email): Juniors on West Sunset D2 (#2), Seniors on West Sunset
Field 1 (#1) -- no short left-field fence for Seniors on #1, and families always know
where to go. Easily-doable subset only: where the SAME start time has a Juniors game on
Field 1 and a Seniors game on D2, swap the two games' fields. Times/opponents/home-away
untouched, so pins, coach overlaps, and balances are unaffected. Week 3 is structurally
stuck (both 9:00 games are Jr, both 12:00 games are Sr) and is left alone per "not worth
shuffling more than that".

Dry-run default; --apply writes data/calendar.pkl.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

FIELD_COLS = ("Full_Field", "Location", "Field")


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    js = c[c["Intended_Division"].astype(str).str.contains("Juniors/Seniors", na=False)]
    n = 0
    for (wk, start), grp in js.groupby(["Week_Name", "Start"]):
        if len(grp) != 2:
            continue
        divs = {i: ("Jr" if str(grp.at[i, "Home_Team"]).startswith("Juniors") else "Sr") for i in grp.index}
        flds = {i: ("F1" if "Field 1" in grp.at[i, "Full_Field"] else "D2") for i in grp.index}
        i, j = grp.index
        # swap only a mixed pair sitting on the wrong fields (Jr on F1 + Sr on D2)
        wrong = {(divs[i], flds[i]), (divs[j], flds[j])} == {("Jr", "F1"), ("Sr", "D2")}
        if wrong:
            for col in FIELD_COLS:
                c.at[i, col], c.at[j, col] = c.at[j, col], c.at[i, col]
            n += 1
            print(f"  {wk} {start}: swapped fields -> Jr on D2, Sr on Field 1")
    print(f"\n{n} same-time field swaps")
    if apply:
        save_frame(c, "calendar.pkl")
        print("applied -> data/calendar.pkl")
    else:
        print("(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
