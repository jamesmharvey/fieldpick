"""Schedule surgery for late swap requests — dry-run by default.

Late-season changes from league leadership arrive as "move this game there"
or "these two teams traded identities". This wraps the frametools swap
primitives behind a preview: it always prints the affected rows before and
after, and only writes data/calendar.pkl when --apply is passed.

    python fieldpick/swap.py slots 51 263            # preview a slot swap
    python fieldpick/swap.py slots 51 263 --apply    # write it
    python fieldpick/swap.py games MAJ-472 MAJ-481 --apply
    python fieldpick/swap.py teams LowerFarm_10 LowerFarm_09 --apply

Works from any directory — paths are anchored to the repo root, so the
wrong-cwd fieldpick/data/ trap can't bite. Never publishes: after applying,
push with ./run.sh --publish-only (checks the tweaked pickle, then publishes
it). A slot swap refuses to touch an unassigned slot unless --unsafe is
passed. Team swaps must stay within one division, and refresh
Home/Away_Team_Name from inputs.team_names on rows where real names are in
use (after assign_names.py). Re-running an applied slots/games swap swaps it
back — Game_IDs travel with their rows, so there is no idempotency guard.
The hardcoded one-offs this replaces are kept for reference in
archive/swap_games.py and archive/swaps.py.
"""

import argparse
import logging
import os
import sys

from frametools import (
    REPO_ROOT,
    apply_team_names,
    game_id_to_slot,
    load_frame,
    save_frame,
    swap_rows_by_slot,
    team_swap,
)
from inputs import team_names

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

SHOW_COLUMNS = [
    "Date", "Day_of_Week", "Start", "End", "Location", "Field",
    "Division", "Home_Team", "Home_Team_Name", "Away_Team", "Away_Team_Name",
    "Game_ID",
]


def show(rows, heading):
    print(f"\n{heading}")
    print(rows.to_string())


def refresh_team_names(frame, slots):
    """Re-map *_Team_Name on swapped sides that are using real names.

    team_swap already keeps sides consistent where the name column holds the
    code (the post-solve state); sides that went through assign_names.py hold
    real names, which must follow their code to its new identity. Per-SIDE,
    not per-row: in a mixed state (one side named, the other still code-as-
    name) only the named side is refreshed, so the bystander side keeps its
    deliberate code-as-name. The mapping is frametools.apply_team_names —
    shared with assign_names.py — and a skip on a side we meant to refresh
    is warning-worthy.
    """
    skipped = []
    for side in ("Home", "Away"):
        named_slots = [
            s for s in slots
            if frame.loc[s, f"{side}_Team_Name"] != frame.loc[s, f"{side}_Team"]
        ]
        if named_slots:
            skipped += apply_team_names(frame, team_names, slots=named_slots, sides=(side,))
    for slot, side, code in skipped:
        logger.warning(
            f"slot {slot}: no team_names entry for {code} in "
            f"{frame.loc[slot, 'Division']!r}; {side}_Team_Name left as "
            f"{frame.loc[slot, f'{side}_Team_Name']!r}"
        )


def main():
    # Anchor to the repo root so data/ and backups/ resolve correctly from
    # any cwd (the parallel fieldpick/data/ state is a recurring trap).
    os.chdir(REPO_ROOT)

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_slots = sub.add_parser("slots", help="swap the games in two calendar slots")
    p_slots.add_argument("slot", type=int, nargs=2)
    p_slots.add_argument("--unsafe", action="store_true",
                         help="allow swapping with an unassigned slot (moves a game)")
    p_games = sub.add_parser("games", help="swap two games by Game_ID")
    p_games.add_argument("game_id", nargs=2)
    p_teams = sub.add_parser("teams", help="swap two team identities season-wide")
    p_teams.add_argument("team", nargs=2)
    for p in (p_slots, p_games, p_teams):
        p.add_argument("--apply", action="store_true",
                       help="write data/calendar.pkl (default: preview only)")

    args = parser.parse_args()

    cFrame = load_frame("data/calendar.pkl")

    if args.command == "slots":
        slots = args.slot
        missing = [s for s in slots if s not in cFrame.index]
        if missing:
            parser.error(f"slot id(s) not in the calendar: {missing}")
    elif args.command == "games":
        try:
            slots = [game_id_to_slot(cFrame, g) for g in args.game_id]
        except IndexError:
            parser.error(f"Game_ID not found in data/calendar.pkl: {args.game_id}")
    else:
        team_a, team_b = args.team
        if team_a == team_b:
            parser.error("cannot swap a team with itself")
        # Each name must exist on its own: team_swap with one typo'd name
        # doesn't swap, it renames the real team to the typo season-wide.
        divisions = {}
        for team in (team_a, team_b):
            rows = (cFrame["Home_Team"] == team) | (cFrame["Away_Team"] == team)
            if not rows.any():
                parser.error(f"no games found for {team}")
            divisions[team] = set(cFrame.loc[rows, "Division"].dropna())
        # Cross-division "swaps" (e.g. AA_01 for AAA_01, one character off)
        # would relabel teams in two divisions and leave both with the other
        # team's real name — identity swaps only make sense within a division.
        if divisions[team_a] != divisions[team_b] or len(divisions[team_a]) != 1:
            parser.error(
                f"teams must be in the same single division: "
                f"{team_a} plays in {sorted(divisions[team_a])}, "
                f"{team_b} plays in {sorted(divisions[team_b])}"
            )
        mask = cFrame[["Home_Team", "Away_Team"]].isin([team_a, team_b]).any(axis=1)
        slots = cFrame.index[mask]

    if args.command != "teams" and slots[0] == slots[1]:
        parser.error("cannot swap a slot or game with itself")

    before = cFrame.loc[slots, SHOW_COLUMNS].copy()
    show(before, f"Before ({len(slots)} rows):")

    if args.command == "teams":
        team_swap(cFrame, team_a, team_b)
        refresh_team_names(cFrame, slots)
    else:
        swap_rows_by_slot(cFrame, slots[0], slots[1],
                          safe=not getattr(args, "unsafe", False))

    after = cFrame.loc[slots, SHOW_COLUMNS]
    show(after, "After:")

    if before.equals(after):
        print("\nNothing changed — see any warning above (refused swap or empty slots). Not saving.")
        sys.exit(1)

    if args.apply:
        save_frame(cFrame, "calendar.pkl")
        logger.info("Saved data/calendar.pkl — publish with ./run.sh --publish-only")
    else:
        print("\nDry run — nothing written. Re-run with --apply to save.")


if __name__ == "__main__":
    main()
