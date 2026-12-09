"""
Prepare sportsConnect.csv for upload by:
1. Splitting into Challenger and non-Challenger CSVs
2. Replacing team codes with team names — from coach roster CSVs for most
   divisions; AAA and Juniors derive from inputs.team_names (the season
   table), with legacy spellings (bare "01", stripped "1") normalized on
   lookup. Challenger codes map to themselves on purpose.
"""

import sys

import pandas as pd
import re
import os
import logging

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()

# Paths
from frametools import REPO_ROOT, normalize_team
from inputs import team_names as season_team_names
base_dir = REPO_ROOT
roster_dir = os.path.join(base_dir, "coach rosters")
input_csv = os.path.join(base_dir, "sportsConnect.csv")
output_challenger = os.path.join(base_dir, "sportsConnect_Challenger.csv")
output_regular = os.path.join(base_dir, "sportsConnect_Regular.csv")


def parse_roster_with_separate_name_column(filepath, team_prefix, division_display_name):
    """
    Parse roster CSVs where team name is in a separate 'Team Name' column.
    Used for: Majors, Lower Farm, Tee Ball

    Returns dict: {'Majors_01': 'Majors Orioles', 'Majors_02': 'Majors Red Sox', ...}
    """
    mapping = {}
    try:
        df = pd.read_csv(filepath, header=None, skip_blank_lines=False)

        # Find the header row (contains 'SFRPD Team #')
        header_row = None
        for idx, row in df.iterrows():
            if 'SFRPD Team #' in str(row.values):
                header_row = idx
                break

        if header_row is None:
            logger.warning(f"Could not find header in {filepath}")
            return mapping

        # Re-read with proper header
        df = pd.read_csv(filepath, skiprows=header_row)

        team_col = 'SFRPD Team #'
        name_col = 'Team Name'

        if team_col not in df.columns or name_col not in df.columns:
            logger.warning(f"Missing columns in {filepath}: {df.columns.tolist()}")
            return mapping

        for _, row in df.iterrows():
            team_str = str(row[team_col]).strip()
            team_name = str(row[name_col]).strip()

            if not team_str or team_str == 'nan' or not team_name or team_name == 'nan':
                continue

            # Extract team number: "Majors Team 1" -> 1
            match = re.search(r'Team\s+(\d+)', team_str)
            if match:
                team_num = int(match.group(1))
                team_code = f"{team_prefix}_{team_num:02d}"
                if team_code not in mapping:  # Only first occurrence (Manager row)
                    full_name = f"{division_display_name} {team_name}"
                    mapping[team_code] = full_name
                    logger.debug(f"  {team_code} -> {full_name}")

    except Exception as e:
        logger.error(f"Error parsing {filepath}: {e}")

    return mapping


def parse_roster_with_embedded_name(filepath, team_prefix, division_display_name):
    """
    Parse roster CSVs where team name is embedded in 'SFRPD Team #' column.
    Format: "Division Team N - TeamName (League)"
    Used for: Rookie, Minors AA, Upper Farm

    Returns dict: {'Rookie_01': 'Rookie Tigers', 'Rookie_02': 'Rookie Cubs', ...}
    """
    mapping = {}
    try:
        df = pd.read_csv(filepath, header=None, skip_blank_lines=False)

        # Find the header row
        header_row = None
        for idx, row in df.iterrows():
            if 'SFRPD Team #' in str(row.values):
                header_row = idx
                break

        if header_row is None:
            logger.warning(f"Could not find header in {filepath}")
            return mapping

        # Re-read with proper header
        df = pd.read_csv(filepath, skiprows=header_row)

        team_col = 'SFRPD Team #'

        if team_col not in df.columns:
            logger.warning(f"Missing SFRPD Team # column in {filepath}")
            return mapping

        for _, row in df.iterrows():
            team_str = str(row[team_col]).strip()

            if not team_str or team_str == 'nan':
                continue

            # Extract team number and name: "Rookie Team 1 - Tigers (AL)" -> 1, "Tigers"
            # Also handles: "Minors AA Team 1 - Red Sox (AL)"
            match = re.search(r'Team\s+(\d+)\s*-\s*([^(]+)', team_str)
            if match:
                team_num = int(match.group(1))
                team_name = match.group(2).strip()
                team_code = f"{team_prefix}_{team_num:02d}"
                if team_code not in mapping:
                    full_name = f"{division_display_name} {team_name}"
                    mapping[team_code] = full_name
                    logger.debug(f"  {team_code} -> {full_name}")

    except Exception as e:
        logger.error(f"Error parsing {filepath}: {e}")

    return mapping


def build_team_name_mapping():
    """Build complete mapping from team codes to team names."""
    mapping = {}

    # Majors - separate Team Name column
    logger.info("Parsing Majors roster...")
    majors_file = os.path.join(roster_dir, "SFLL Spring 2026 Coach Roster - Majors (1).csv")
    mapping.update(parse_roster_with_separate_name_column(majors_file, "Majors", "Majors"))

    # Lower Farm - separate Team Name column
    logger.info("Parsing Lower Farm roster...")
    lower_farm_file = os.path.join(roster_dir, "SFLL Spring 2026 Coach Roster - Lower Farm (1).csv")
    mapping.update(parse_roster_with_separate_name_column(lower_farm_file, "LowerFarm", "Lower Farm"))

    # Tee Ball - separate Team Name column
    logger.info("Parsing Tee Ball roster...")
    tee_ball_file = os.path.join(roster_dir, "SFLL Spring 2026 Coach Roster - Tee Ball (1).csv")
    mapping.update(parse_roster_with_separate_name_column(tee_ball_file, "TeeBall", "Tee Ball"))

    # Rookie - embedded name
    logger.info("Parsing Rookie roster...")
    rookie_file = os.path.join(roster_dir, "SFLL Spring 2026 Coach Roster - Rookie (1).csv")
    mapping.update(parse_roster_with_embedded_name(rookie_file, "Rookie", "Rookie"))

    # Minors AA - embedded name
    logger.info("Parsing Minors AA roster...")
    aa_file = os.path.join(roster_dir, "SFLL Spring 2026 Coach Roster - Minors AA (A2) (1).csv")
    mapping.update(parse_roster_with_embedded_name(aa_file, "AA", "AA"))

    # Upper Farm - embedded name
    logger.info("Parsing Upper Farm roster...")
    upper_farm_file = os.path.join(roster_dir, "SFLL Spring 2026 Coach Roster - Upper Farm (1).csv")
    mapping.update(parse_roster_with_embedded_name(upper_farm_file, "UpperFarm", "Upper Farm"))

    # AAA and Juniors name maps derive from the season table in inputs.py —
    # single source (a hardcoded copy here once drifted), keyed canonically;
    # replace_team_names normalizes legacy spellings ("01", "1") on lookup.
    logger.info("Adding AAA team mappings...")
    mapping.update({code: f"AAA {name}" for code, name in season_team_names["Minors AAA"].items()})

    # Juniors
    logger.info("Adding Juniors team mappings...")
    mapping.update({code: f"Juniors {name}" for code, name in season_team_names["Juniors"].items()})
    # Challenger maps codes to themselves (deliberate, matching what was
    # published); deriving it here keeps the unmapped-teams warning quiet for
    # known-good codes so it only fires on genuine problems.
    mapping.update(dict(season_team_names["Challenger"]))

    # Note: Challenger rosters are missing
    # These will keep their original team codes

    return mapping


def replace_team_names(df, mapping):
    """Replace team codes with team names in HomeTeam and AwayTeam columns."""
    unmapped = set()

    def replace_team(team_code):
        if pd.isna(team_code):
            return team_code
        team_code = str(team_code).strip()
        # Normalize legacy bare AAA spellings so one canonical AAA_NN map key
        # serves "01", "1", and "AAA_01" alike.
        lookup = normalize_team(team_code)
        if lookup in mapping:
            return mapping[lookup]
        else:
            unmapped.add(team_code)
            return team_code  # Keep original if no mapping

    df['HomeTeam'] = df['HomeTeam'].apply(replace_team)
    df['AwayTeam'] = df['AwayTeam'].apply(replace_team)

    if unmapped:
        logger.warning(f"Unmapped teams (kept original): {sorted(unmapped)}")

    return df


def fix_team_names(df):
    """Fix team name variations (e.g., DBacks -> Diamondbacks)."""
    df['HomeTeam'] = df['HomeTeam'].str.replace('DBacks', 'Diamondbacks', regex=False)
    df['AwayTeam'] = df['AwayTeam'].str.replace('DBacks', 'Diamondbacks', regex=False)
    return df


def fix_location_names(df):
    """Fix location names to match Sports Connect system."""
    location_fixes = {
        'Balboa': 'Balboa Park',
        'Christopher': 'Christopher Park',
        'Jackson Park': 'Jackson',
    }
    df['Location'] = df['Location'].replace(location_fixes)
    return df


def get_division_from_team(team_code):
    """Extract division from team code."""
    if pd.isna(team_code):
        return None
    team_code = str(team_code).strip()

    # Check prefixes
    if team_code.startswith('Majors'):
        return 'Majors'
    elif team_code.startswith('AA_'):
        return 'AA'
    elif team_code.startswith('Rookie'):
        return 'Rookie'
    elif team_code.startswith('LowerFarm'):
        return 'Lower Farm'
    elif team_code.startswith('UpperFarm'):
        return 'Upper Farm'
    elif team_code.startswith('TeeBall'):
        return 'Tee Ball'
    elif team_code.startswith('Juniors'):
        return 'Juniors'
    elif team_code.startswith('Challenger'):
        return 'Challenger'
    # AAA: AAA_NN in current calendars, legacy bare "01".."10" (or "1".."9")
    # in the pre-decode-fix 2026 sample record. Normalize, then bound to the
    # season's roster (single source — a literal copy here would desync when
    # the team count changes) so numeric junk doesn't classify as AAA.
    elif normalize_team(team_code) in season_team_names["Minors AAA"]:
        return 'AAA'
    else:
        return None


def main():
    # Build team name mapping from rosters
    logger.info("Building team name mapping from coach rosters...")
    mapping = build_team_name_mapping()
    logger.info(f"Loaded {len(mapping)} team name mappings")

    # Print mapping for verification
    logger.info("Team mappings:")
    for code in sorted(mapping.keys()):
        logger.info(f"  {code} -> {mapping[code]}")

    # Read sportsConnect.csv
    logger.info(f"Reading {input_csv}...")
    df = pd.read_csv(input_csv)
    logger.info(f"Loaded {len(df)} games")

    # Add division column based on HomeTeam
    df['Division'] = df['HomeTeam'].apply(get_division_from_team)

    # Replace team names
    logger.info("Replacing team codes with team names...")
    df = replace_team_names(df, mapping)

    # Fix team name variations (DBacks -> Diamondbacks)
    logger.info("Fixing team name variations...")
    df = fix_team_names(df)

    # Fix location names
    logger.info("Fixing location names...")
    df = fix_location_names(df)

    # Validate BEFORE writing: a row whose HomeTeam maps to no division
    # would silently vanish from every upload file — fail loudly while the
    # on-disk upload CSVs are still the previous (good) ones.
    unassigned = df[df['Division'].isna()]
    if not unassigned.empty:
        logger.error(
            f"{len(unassigned)} game(s) mapped to NO division and would be "
            f"written to no upload file — unrecognized HomeTeam value(s): "
            f"{sorted({str(v) for v in unassigned['HomeTeam']})}. Check the team "
            "tables in inputs.py (a typo'd key silently orphans a team's home "
            "games). No upload files were written."
        )
        sys.exit(1)

    # Split by division and save each to its own file
    divisions = df['Division'].dropna().unique()
    division_dfs = {}

    for division in sorted(divisions):
        div_df = df[df['Division'] == division].copy()
        # Remove the Division column before saving
        div_df = div_df.drop(columns=['Division'])

        # Create filename (replace spaces with underscores)
        filename = f"sportsConnect_{division.replace(' ', '_')}.csv"
        filepath = os.path.join(base_dir, filename)

        logger.info(f"Saving {filepath} ({len(div_df)} games)...")
        div_df.to_csv(filepath, index=False)
        division_dfs[division] = div_df

    written = sum(len(d) for d in division_dfs.values())
    logger.info(f"Done! {written} of {len(df)} loaded games written across {len(division_dfs)} files")

    return mapping, division_dfs


if __name__ == "__main__":
    main()
