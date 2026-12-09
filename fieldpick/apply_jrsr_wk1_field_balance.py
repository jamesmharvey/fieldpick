"""Even out who carries the 6 structurally-forced non-preferred Jr/Sr field games
(wks 1,6,8 have Sr/Sr at 9:00 and Jr/Jr at 12:00, so one Sr game must take D2's short
fence and one Jr game F1 each of those weeks -- the count can't drop without moving
AA_04's times, which this operation preserves). Two within-timeslot FIELD swaps, both Week 1:

  9:00:  Sr_03v02 (D2) <-> Sr_01v04 (F1)   Sr D2 exposure 1/2/3/0 -> 2/1/2/1 (max 3->2)
  12:00: Jr_02v01 (D2) <-> Jr_04v03 (F1)   Jr F1 exposure 1/1/3/1 -> 2/2/2/0 (max 3->2)

Times, opponents, home/away untouched -- pins and coach conflicts unaffected (WS fields
share one B2B_OK_SET, so back-to-backs are identical too). Enumerated over all within-
slot choices for wks 1,6,8: these single-week swaps reach the most even split possible.
Dry-run default; --apply writes data/calendar.pkl.
"""
import sys

sys.path.insert(0, "fieldpick")
from frametools import load_frame, save_frame  # noqa: E402

FIELD_COLS = ("Full_Field", "Location", "Field", "Region", "Size", "Type", "Infield")
SWAPS = [("Week 1", "09:00"), ("Week 1", "12:00")]


def run(apply=False):
    c = load_frame("data/calendar.pkl")
    js = c["Intended_Division"].astype(str).str.contains("Juniors/Seniors", na=False)
    for wk, start in SWAPS:
        idx = c.index[js & (c["Week_Name"] == wk) & (c["Start"] == start)]
        assert len(idx) == 2, f"{wk} {start}: {len(idx)} rows"
        a, b = idx
        for col in FIELD_COLS:
            c.at[a, col], c.at[b, col] = c.at[b, col], c.at[a, col]
        for i in (a, b):
            print(f"  {wk} {start}: {c.at[i,'Home_Team']}v{c.at[i,'Away_Team']} -> {c.at[i,'Full_Field']}")
    if apply:
        save_frame(c, "calendar.pkl")
        print("applied -> data/calendar.pkl")
    else:
        print("(dry run; --apply to write)")


if __name__ == "__main__":
    run(apply="--apply" in sys.argv)
