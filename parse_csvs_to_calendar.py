import pandas as pd
import re
from pathlib import Path
from collections import defaultdict

# Field code to location/field mapping based on Fields Key CSV and current script
FIELD_MAPPING = {
    # Saturday
    'TEP': ('Tepper', 'Field 1'),
    'PGM': ('Paul Goode', 'Main'),
    'FSN': ('Fort Scott', 'North Diamond'),
    'FSS': ('Fort Scott', 'South Diamond'),
    'RSD2': ('Rossi', 'Field 2'),
    'RSD1': ('Rossi', 'Field 1'),
    'APT': ('Aptos', 'Field 1'),  # New field, guessing
    'JKD2': ('Jackson Park', 'Diamond 2'),  # Assuming Jackson Park D2
    # Sunday
    'RIOR': ('Riordan', 'Field 1'),
    'HOL': ('Holly Park', 'Field 1'),  # Guessing HOL = Holly Park
    'LAR': ('Larsen', 'Field 1'),
    'SR': ('Sunset Rec', 'Diamond'),  # Sunset Rec
    'Upper': ('Upper Noe', 'Field 1'),  # Guessing Upper = Upper Noe
    'WSD1': ('West Sunset', 'Field 1'),
    'WSD2': ('West Sunset', 'D2'),
    'WSD3': ('West Sunset', 'Field 3'),
    # Weekdays
    'CHS': ('Christopher', 'Field 1'),  # Guessing
    'CAD2': ('Crocker Amazon', 'D2'),
    'KBD1': ('Kimbell', 'Diamond 1'),
    'KBD2': ('Kimbell', 'Diamond 2'),
    'KBD3': ('Kimbell', 'Diamond 3'),
    'MCP': ('McCoppin', 'Field 1'),  # McCoppin
    'BBD2': ('Balboa', 'D2'),
    'SSD1': ('South Sunset', 'Diamond 1'),
    'SSD2': ('South Sunset', 'Diamond 2'),
    'MSC': ('Moscone', 'D4'),  # Moscone for Juniors
}

# Division code mapping
DIVISION_MAPPING = {
    'TB': 'Tee Ball',
    'LF': 'Lower Farm',
    'UF': 'Upper Farm',
    'RK': 'Rookie',
    'A2': 'Minors AA',
    'A3': 'Minors AAA',
    'MJ': 'Majors',
    'JR': 'Juniors',
    'CH': 'Challenger',
}

# Day to file mapping
DAY_FILES = {
    'Saturday': '2026-field-matrix/SFLL 2026 Spring Fields+Schedule Matrix_SFRPD 20260112_FINAL MATRIX - Regular Season_Sat_2026.csv',
    'Sunday': '2026-field-matrix/SFLL 2026 Spring Fields+Schedule Matrix_SFRPD 20260112_FINAL MATRIX - Regular Season_Sun_2026.csv',
    'Tuesday': '2026-field-matrix/SFLL 2026 Spring Fields+Schedule Matrix_SFRPD 20260112_FINAL MATRIX - Regular Season_Tue_2026.csv',
    'Wednesday': '2026-field-matrix/SFLL 2026 Spring Fields+Schedule Matrix_SFRPD 20260112_FINAL MATRIX - Regular Season_Wed_2026.csv',
    'Thursday': '2026-field-matrix/SFLL 2026 Spring Fields+Schedule Matrix_SFRPD 20260112_FINAL MATRIX - Regular Season_Thur_2026.csv',
    'Friday': '2026-field-matrix/SFLL 2026 Spring Fields+Schedule Matrix_SFRPD 20260112_FINAL MATRIX - Regular Season_Fri_2026.csv',
}

def parse_time_slot(cell_value):
    """Parse a cell value like 'MJ (2.5 hr)' to extract division and duration"""
    if pd.isna(cell_value) or cell_value.strip() == '':
        return None

    # Match pattern like "MJ (2.5 hr)" or "JR (3 hr) SF @SF"
    match = re.match(r'(\w+)\s*\((\d+(?:\.\d+)?)\s*hr\)', str(cell_value))
    if match:
        div_code = match.group(1)
        duration_hrs = float(match.group(2))
        return {
            'division_code': div_code,
            'division': DIVISION_MAPPING.get(div_code, div_code),
            'duration': duration_hrs
        }
    return None

def parse_csv_for_day(csv_path, day_name):
    """Parse a CSV file and extract time slots for a given day"""
    df = pd.read_csv(csv_path)

    # First column is time, rest are field codes
    time_col = df.columns[0]
    field_codes = df.columns[1:]

    time_slots = []

    for _, row in df.iterrows():
        time_str = str(row[time_col]).strip()

        # Skip if not a valid time
        if ':' not in time_str:
            continue

        # Parse each field for this time
        for field_code in field_codes:
            cell_value = row[field_code]
            slot_info = parse_time_slot(cell_value)

            if slot_info:
                field_mapping = FIELD_MAPPING.get(field_code)
                if not field_mapping:
                    print(f"WARNING: No mapping for field code '{field_code}'")
                    continue

                location, field_name = field_mapping

                # Calculate end time
                start_hour, start_min = map(int, time_str.split(':'))
                duration_mins = int(slot_info['duration'] * 60)
                end_mins = start_hour * 60 + start_min + duration_mins
                end_hour = end_mins // 60
                end_min = end_mins % 60

                time_slots.append({
                    'day': day_name,
                    'location': location,
                    'field': field_name,
                    'division': slot_info['division'],
                    'start_time': f"{start_hour:02d}:{start_min:02d}",
                    'end_time': f"{end_hour:02d}:{end_min:02d}",
                })

    return time_slots

def group_time_slots(time_slots):
    """Group time slots by division, day, location, and field"""
    from collections import defaultdict

    grouped = defaultdict(list)

    for slot in time_slots:
        key = (slot['division'], slot['day'], slot['location'], slot['field'])
        grouped[key].append((slot['start_time'], slot['end_time']))

    return grouped

def generate_python_code(grouped_slots):
    """Generate Python code for create-calendar.py"""

    # Group by division for better organization
    by_division = defaultdict(list)
    for key, times in grouped_slots.items():
        division, day, location, field = key
        by_division[division].append({
            'day': day,
            'location': location,
            'field': field,
            'times': times
        })

    # Order divisions
    division_order = [
        'Tee Ball', 'Lower Farm', 'Upper Farm', 'Rookie',
        'Minors AA', 'Minors AAA', 'Majors', 'Juniors', 'Challenger'
    ]

    code_lines = []

    for division in division_order:
        if division not in by_division:
            continue

        code_lines.append(f"\n##################################################")
        code_lines.append(f"# {division}\n")

        slots = by_division[division]

        # Group by day for organization
        by_day = defaultdict(list)
        for slot in slots:
            by_day[slot['day']].append(slot)

        day_order = ['Saturday', 'Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']

        for day in day_order:
            if day not in by_day:
                continue

            for slot in by_day[day]:
                # Determine end_day variable based on division
                if division in ['Tee Ball', 'Lower Farm', 'Upper Farm']:
                    end_var = 'end_tee_farm'
                elif division == 'Rookie':
                    end_var = 'end_rookie'
                elif division in ['Minors AA', 'Minors AAA', 'Majors']:
                    end_var = 'end_a2_a3_maj'
                elif division == 'Juniors':
                    end_var = 'end_juniors'
                elif division == 'Challenger':
                    end_var = 'end_challenger'
                else:
                    end_var = 'end_tee_farm'  # default

                times_str = ",\n        ".join([f'("{start}", "{end}")' for start, end in slot['times']])

                code_lines.append(f"cFrame = add_time_slots(")
                code_lines.append(f'    locations=["{slot["location"]}"],')
                code_lines.append(f'    fields=["{slot["field"]}"],')
                code_lines.append(f'    intended_division="{division}",')
                code_lines.append(f'    days_of_week=["{day}"],')
                code_lines.append(f'    start_day=regular_start,')
                code_lines.append(f'    end_day={end_var},')
                code_lines.append(f'    times=[')
                code_lines.append(f'        {times_str}')
                code_lines.append(f'    ],')
                code_lines.append(f'    input=cFrame,')
                code_lines.append(f')\n')

    return '\n'.join(code_lines)

# Main execution
if __name__ == '__main__':
    all_time_slots = []

    for day, csv_file in DAY_FILES.items():
        print(f"Parsing {day}...")
        slots = parse_csv_for_day(csv_file, day)
        all_time_slots.extend(slots)
        print(f"  Found {len(slots)} time slots")

    print(f"\nTotal time slots: {len(all_time_slots)}")

    grouped = group_time_slots(all_time_slots)
    print(f"Grouped into {len(grouped)} unique slot definitions")

    python_code = generate_python_code(grouped)

    # Write to output file
    output_file = 'generated_calendar_slots.py'
    with open(output_file, 'w') as f:
        f.write(python_code)

    print(f"\nGenerated Python code written to {output_file}")
    print("\nPreview:")
    print(python_code[:1000])
