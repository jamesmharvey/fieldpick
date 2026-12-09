# fieldpick

Field-pick league scheduling software for San Francisco Little League (4th rewrite).

Pandas DataFrames hold the season calendar and team list; per-division PuLP
linear-programming models (CBC solver) assign matchups into field time slots.
Results publish to a Google Sheet and export as SportsConnect upload CSVs.

# Developer setup

Use Python 3.14, CBC, and the native PDF libraries:

```bash
# macOS (Ubuntu: apt install coinor-cbc libpango-1.0-0 libpangoft2-1.0-0)
brew install cbc pango
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python examples/small_solve.py
```

CBC must be on PATH (`CBC_PATH` overrides). The small example solves a four-team
round robin with a ten-second solver limit, writes no files and never publishes.
Tests also exercise the actual PDF template and calendar generation.

# Running

```bash
./test_pipeline.sh        # full season in isolated scratch space; no publishing
./run.sh                  # scratch solve + checks, then promote local calendar
./run.sh --publish        # fresh solve + checks, then publish
./run.sh --publish-only   # validate/publish the current local calendar
```

**The supplied strict full-season configuration is not verified to solve.**
Simpler configurations can solve quickly; adding coach conflicts and field-balance
bounds can make the problem much harder. Failed solves leave the current calendar
unchanged; previous file contents are backed up before
successful replacement. Scratch directories are retained for diagnosis.

This is a specialized SFLL tool, not yet a general league configuration interface.
Season rules span `fieldpick/inputs.py` (teams, shared-coach constraints and pins),
`create-calendar.py` and `fall-2026-field-matrix.csv` (dates and field slots),
`pulpFall.py` (solve groups and field bounds), and `checks.py` (fall validation).
The supplied configuration contains SFLL-specific rules. Archived scripts
and one-off utilities are historical references and may require private input
files not distributed here. Older season notes below are background, not the
current rule specification.

An optional warm start must be a separate **trusted local** snapshot:

```bash
cp data/calendar.pkl data/calendar-seed.pkl
FALL_SEED_CALENDAR="$PWD/data/calendar-seed.pkl" ./test_pipeline.sh
```

Pickle deserialization can execute code. Never load another person's downloaded
pickle, accept pickle uploads, or expose these scripts as a hosted service. The
seed supplies starting values, not fixed assignments; CBC may reject or repair it.

# Optional Google Sheets publishing

No live Sheet is configured by default. Create a dedicated service account, share
only the intended spreadsheet with it, and keep its credential in ignored local
`secret.json` (`chmod 600 secret.json`). The client requests Sheets access only.
Set `FIELDPICK_SPREADSHEET_ID` locally; the historical Juniors-only publisher uses
`FIELDPICK_JUNIORS_SPREADSHEET_ID`. Neither value belongs in committed configuration.
See `secret.example.json` for the shape, not a working credential.

Both publish modes overwrite the selected Sheet and local export. Inspect the
schedule first. For an intentionally new season record, after successful schedule
validation, run `.venv/bin/python fieldpick/export_sportsconnect.py --force` once.
Ordinary publishing then uses the existing export's staleness guard. Do not use
`--force` to bypass a mismatch with an existing operational record.

# Private data and contributions

Rosters, saved schedules, generated exports and artwork are excluded from the
repository. Keep real league data in local, ignored files.
Keep all real contacts and credentials out of commits. Install Gitleaks 8.30.1 and
run `./scripts/install-hooks.sh` for local checks; CI scans the source tree.
See SECURITY.md and NOTICE.

# Season Notes and Goals

Scheduling philosophy and per-division guidelines (written around 2023; the
philosophy holds, but division specifics drift season to season — `fieldpick/inputs.py`
is the source of truth for the current season).

**Warning** 
These are guidelines and not to be considered official policy of Little League.


## Lower Divisions

### Tee Ball
- Saturdays
- Smaller fields (eg. Paul Goode, Larsen)
- 90 minute time slots

### Lower Farm
- Sundays
- Smaller fields (eg. Paul Goode, Larsen, Christopher)
- 120 minute time slots

###  Upper Farm
- Saturdays
- Medium Fields (Christopher, Rossi, Fort Scott South)
- 120 minutes time slots


## Upper Divisions
- Adds midweek games
- No Mondays (as long as Rec/Park doesn't assign)
- Try to have one blocked of day for each Division
- 150 minute time slots
- With each step up, generally more games on TI fields

### Rookie
- No Mondays, No Fridays
- No TI Weekday
- Ft. Scott - South	Ft. Scott - North	Tepper	Ketcham	Kimbell D1 NW
- At least one game on TI

### Minors AA
- No Mondays, No Wednesdays
- Every weekend and every one week day every other week
- Every weekend and every one week day every other week
- At least one game on TI


### Minors AAA
- No Mondays, No Tuesdays
- Every weekend and every one week day every other week

### Majors
- More TI Weekdays (predominantly on TI in general)
- No Mondays, No Thursdays
- Before and after Challenger on Tepper on Sundays
- Shoot for every weekend and one day during the week

## Special Divisions

### Juniors
- Bigger fields (60/90) (Balboa - Sweeney, Paul Goode Main)
- 180 minute slots
- No TI
- Often PA will handle this schedule, but fields are set by time and size
- Spring 2023
-- 7 team (odd #, which is trickier to accommodate)
-- Had to allow back to back (one team per weekend sat/sun) to get 10 games per team


### Challenger
- Dedicated Tepper 2pm Sundays
- Put Majors on Tepper before and after them to assist
- Usually also gets a spot on Riordan.


### Softball
Not currently scheduled (2023)


## Field and Timing Notes


### Fields 

See inputs.py for specs like field size and turf vs grass, etc.

Balance Tepper and Ketcham on TI per team. 

Fields without fences are more appropriate for younger divisions.

Fields where the outfields are often used by other sports or casual use (eg. Rossi) are more appropriate for younger divisions.

Normally we "pre-carve" up these fields for lower divisions in to shorter time slots appropriate for the division.

### Timing

No Back to back games. (two days in a row) (exception for Juniors)

No more than 3 games in 5 consecutive days.

IDEAL: No more than 3 games in 6 consecutive days.

Be mindful of sunset times. (is looked up in schedule creation tool)

Some fields (Kimbell/South Sunset) have lights.

TI fields can go until 7pm (19:00) on weekends after the time change.
(4 games/day)
09:00-11:30
11:30-14:00
14:00-16:30
16:30-19:00

Typically we don't play on Easter weekend.

Typically we schedule a day at a Giants game. (Saturday before Easter in 2023)

Typically we don't play on Memorial Day weekend.


### Field Start vs Game Start

Field start is when we officially have access to the field.
Game start is when the first pitch should be thrown.

Field time is when the prior team should be off and new teams should take the fields for warmups. (Usually one team infield, one outfield and then swapped.)

For TB to Farm (90 and 120 min time slots), we start the game 15m after Field Start.

For Rookie and up (150 min time slots), we start the game 30m after Field Start.
