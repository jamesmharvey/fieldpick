#!/usr/bin/env python3
"""
Generate playoff schedule CSVs for Sports Connect upload.
Maps placeholder team codes to actual team names.
"""

import pandas as pd
import random
import os

# Define the base directory
from frametools import REPO_ROOT
base_dir = REPO_ROOT
raw_dir = os.path.join(base_dir, "playoff_schedules_raw")
output_dir = base_dir  # Output to main project directory

# AA Division - explicit mapping from user
AA_MAPPING = {
    'A2_AL_1': 'AA Angels',
    'A2_AL_2': 'AA Tigers',
    'A2_AL_3': 'AA Red Sox',
    'A2_AL_4': 'AA Athletics',
    'A2_AL_5': 'AA Orioles',
    'A2_NL_1': 'AA Mets',
    'A2_NL_2': 'AA Reds',
    'A2_NL_3': 'AA Diamondbacks',
    'A2_NL_4': 'AA Phillies',
    'A2_NL_5': 'AA Giants',
}

# Teams classified by league (based on actual MLB affiliations)
AL_TEAMS = ['Angels', 'Athletics', 'Orioles', 'Tigers', 'Red Sox', 'Royals', 'Mariners']
NL_TEAMS = ['Giants', 'Mets', 'Phillies', 'Reds', 'Diamondbacks', 'Cubs', 'Padres']

# Location name corrections (raw schedule -> sportsConnect format)
LOCATION_FIXES = {
    'Balboa': 'Balboa Park',
}

# Field name corrections: (Location, Field) -> corrected Field
FIELD_FIXES = {
    ('Rossi', 'Diamond 2'): 'Field 2',
    ('McCoppin', 'Diamond'): 'Field 1',
}


def get_teams_from_sportsconnect(division_name):
    """Extract unique team names from a sportsConnect CSV."""
    csv_path = os.path.join(base_dir, f"sportsConnect_{division_name}.csv")
    df = pd.read_csv(csv_path)

    # Get all unique teams from both HomeTeam and AwayTeam
    home_teams = set(df['HomeTeam'].dropna().unique())
    away_teams = set(df['AwayTeam'].dropna().unique())
    all_teams = home_teams.union(away_teams)

    return list(all_teams)


def classify_teams_by_league(teams, division_prefix):
    """
    Classify teams into AL and NL based on team name.
    Returns dict with 'AL' and 'NL' lists.
    """
    al_teams = []
    nl_teams = []

    for team in teams:
        # Extract just the team name (remove division prefix)
        team_name = team.replace(f"{division_prefix} ", "")

        if team_name in AL_TEAMS:
            al_teams.append(team)
        elif team_name in NL_TEAMS:
            nl_teams.append(team)
        else:
            print(f"Warning: Could not classify team '{team}' as AL or NL")

    return {'AL': al_teams, 'NL': nl_teams}


def create_random_mapping(prefix, al_teams, nl_teams, al_count, nl_count):
    """
    Create a random mapping from placeholder codes to actual team names.
    prefix: e.g., 'MJ', 'A3', 'RK', 'JR'
    """
    mapping = {}

    # Shuffle the teams
    al_shuffled = al_teams.copy()
    nl_shuffled = nl_teams.copy()
    random.shuffle(al_shuffled)
    random.shuffle(nl_shuffled)

    # Map AL teams
    for i in range(1, al_count + 1):
        if i <= len(al_shuffled):
            mapping[f'{prefix}_AL_{i}'] = al_shuffled[i - 1]

    # Map NL teams
    for i in range(1, nl_count + 1):
        if i <= len(nl_shuffled):
            mapping[f'{prefix}_NL_{i}'] = nl_shuffled[i - 1]

    return mapping


def get_slot_counts(raw_csv_path):
    """Count how many AL and NL slots are needed based on raw schedule."""
    df = pd.read_csv(raw_csv_path)

    al_slots = set()
    nl_slots = set()

    for col in ['Home', 'Away']:
        for val in df[col].dropna().unique():
            if isinstance(val, str) and val != '-':
                if '_AL_' in val:
                    # Extract the number
                    parts = val.split('_AL_')
                    if len(parts) == 2:
                        al_slots.add(int(parts[1]))
                elif '_NL_' in val:
                    parts = val.split('_NL_')
                    if len(parts) == 2:
                        nl_slots.add(int(parts[1]))

    return max(al_slots) if al_slots else 0, max(nl_slots) if nl_slots else 0


def classify_game_league(team_name, division_prefix):
    """Determine if a game is AL or NL based on team name."""
    base_name = team_name.replace(f"{division_prefix} ", "")
    if base_name in AL_TEAMS:
        return 'AL'
    elif base_name in NL_TEAMS:
        return 'NL'
    return None


def process_playoff_schedule(raw_csv_path, mapping, division_display_name, output_name):
    """
    Process a raw playoff schedule and output separate AL and NL sportsConnect CSVs.
    """
    df = pd.read_csv(raw_csv_path)

    al_rows = []
    nl_rows = []

    for _, row in df.iterrows():
        home = row['Home']
        away = row['Away']

        # Skip games with no teams (dashes or empty)
        if pd.isna(home) or pd.isna(away) or home == '-' or away == '-' or home == '' or away == '':
            continue

        # Map team codes to names
        home_name = mapping.get(home, home)
        away_name = mapping.get(away, away)

        # Convert date format from M/D/YYYY to YYYY-MM-DD
        date_str = row['Date']
        if '/' in str(date_str):
            parts = date_str.split('/')
            month, day, year = parts
            date_formatted = f"{year}-{int(month):02d}-{int(day):02d}"
        else:
            date_formatted = date_str

        # Calculate end time (assume 2.5 hour games)
        start_time = row['Time']
        start_parts = str(start_time).split(':')
        start_hour = int(start_parts[0])
        start_min = int(start_parts[1]) if len(start_parts) > 1 else 0

        end_hour = start_hour + 2
        end_min = start_min + 30
        if end_min >= 60:
            end_hour += 1
            end_min -= 60

        end_time = f"{end_hour:02d}:{end_min:02d}"
        start_time_formatted = f"{start_hour:02d}:{start_min:02d}"

        # Fix location names
        location = row['Location']
        location = LOCATION_FIXES.get(location, location)

        # Fix field names (location-specific)
        field = row['Field']
        field = FIELD_FIXES.get((location, field), field)

        game_row = {
            'RoundNo': row['Round'],
            'HomeTeam': home_name,
            'AwayTeam': away_name,
            'MatchDate': date_formatted,
            'StartTime': start_time_formatted,
            'EndTime': end_time,
            'Location': location,
            'Field': field
        }

        league = classify_game_league(home_name, division_display_name)
        if league == 'AL':
            al_rows.append(game_row)
        elif league == 'NL':
            nl_rows.append(game_row)
        else:
            print(f"Warning: Could not classify game {home_name} vs {away_name}")

    for league, rows in [('AL', al_rows), ('NL', nl_rows)]:
        if not rows:
            continue
        for i, r in enumerate(rows, 1):
            r['SortOrder'] = i
        output_df = pd.DataFrame(rows, columns=[
            'SortOrder', 'RoundNo', 'HomeTeam', 'AwayTeam',
            'MatchDate', 'StartTime', 'EndTime', 'Location', 'Field'
        ])
        output_path = os.path.join(output_dir, f"sportsConnect_Playoff_{output_name}_{league}.csv")
        output_df.to_csv(output_path, index=False)
        print(f"Created {output_path} with {len(rows)} games")


def main():
    random.seed()  # Use system time for randomness

    # Define the divisions and their configurations
    divisions = {
        'AA': {
            'raw_file': 'Round Robin Playoff Schedule Draft January 31 - AA Schedule.csv',
            'mapping': AA_MAPPING,
            'sc_name': 'AA',
            'prefix': 'A2',
            'display_name': 'AA'
        },
        'AAA': {
            'raw_file': 'Round Robin Playoff Schedule Draft January 31 - AAA Schedule.csv',
            'sc_name': 'AAA',
            'prefix': 'A3',
            'display_name': 'AAA'
        },
        'Majors': {
            'raw_file': 'Round Robin Playoff Schedule Draft January 31 - Majors Schedule.csv',
            'sc_name': 'Majors',
            'prefix': 'MJ',
            'display_name': 'Majors'
        },
        'Rookie': {
            'raw_file': 'Round Robin Playoff Schedule Draft January 31 - Rookie Schedule.csv',
            'sc_name': 'Rookie',
            'prefix': 'RK',
            'display_name': 'Rookie'
        },
        'Juniors': {
            'raw_file': 'Round Robin Playoff Schedule Draft January 31 - Juniors Schedule.csv',
            'sc_name': 'Juniors',
            'prefix': 'JR',
            'display_name': 'Juniors'
        }
    }

    for div_name, config in divisions.items():
        print(f"\nProcessing {div_name}...")

        raw_path = os.path.join(raw_dir, config['raw_file'])

        if 'mapping' in config:
            # Use explicit mapping (AA)
            mapping = config['mapping']
        else:
            # Get teams from sportsConnect and create random mapping
            teams = get_teams_from_sportsconnect(config['sc_name'])
            classified = classify_teams_by_league(teams, config['display_name'])

            # Get slot counts from raw schedule
            al_count, nl_count = get_slot_counts(raw_path)

            print(f"  Found {len(classified['AL'])} AL teams, need {al_count} slots")
            print(f"  Found {len(classified['NL'])} NL teams, need {nl_count} slots")

            mapping = create_random_mapping(
                config['prefix'],
                classified['AL'],
                classified['NL'],
                al_count,
                nl_count
            )

            print(f"  Random mapping: {mapping}")

        process_playoff_schedule(
            raw_path,
            mapping,
            config['display_name'],
            div_name
        )


if __name__ == '__main__':
    main()
