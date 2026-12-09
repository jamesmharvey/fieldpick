import pandas as pd
from frametools import load_frame

cFrame = load_frame('data/calendar.pkl')

good_fields = ["Tepper - Field 1", "West Sunset - Field 3", "Kimbell - Diamond 1"]
bad_fields = ["Fort Scott - North Diamond", "Fort Scott - South Diamond"]

def analyze_division(division_name):
    print(f"\n{'='*70}")
    print(f"{division_name} - Balance Analysis")
    print(f"{'='*70}")

    div_games = cFrame[cFrame['Division'] == division_name].copy()

    # Get unique teams
    teams = pd.concat([div_games['Home_Team'], div_games['Away_Team']]).unique()
    teams = sorted([t for t in teams if pd.notna(t)])

    results = []
    for team in teams:
        team_games = div_games[(div_games['Home_Team'] == team) | (div_games['Away_Team'] == team)]

        # Day of week counts
        dow_counts = team_games['Day_of_Week'].value_counts()

        # Field balance
        good_count = len(team_games[team_games['Full_Field'].isin(good_fields)])
        bad_count = len(team_games[team_games['Full_Field'].isin(bad_fields)])

        # TI weeknight games
        ti_weeknight = len(team_games[
            (team_games['Region'] == 'TI') &
            (team_games['Day_of_Week'].isin(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']))
        ])

        # TI vs SF
        ti_total = len(team_games[team_games['Region'] == 'TI'])
        sf_total = len(team_games[team_games['Region'] == 'SF'])

        results.append({
            'Team': team,
            'Total': len(team_games),
            'Sat': dow_counts.get('Saturday', 0),
            'Sun': dow_counts.get('Sunday', 0),
            'Tue': dow_counts.get('Tuesday', 0),
            'Wed': dow_counts.get('Wednesday', 0),
            'Thu': dow_counts.get('Thursday', 0),
            'Fri': dow_counts.get('Friday', 0),
            'Good': good_count,
            'Bad': bad_count,
            'TI': ti_total,
            'SF': sf_total,
            'TI_Weeknight': ti_weeknight
        })

    df = pd.DataFrame(results)

    # Print summary
    print("\nPer-team breakdown:")
    print(df.to_string(index=False))

    # Print spreads
    print(f"\n{'Metric':<20} {'Min':<6} {'Max':<6} {'Spread':<8} {'Issue?'}")
    print("-" * 60)

    metrics = [
        ('Saturday', 'Sat'),
        ('Sunday', 'Sun'),
        ('Tuesday', 'Tue'),
        ('Wednesday', 'Wed'),
        ('Thursday', 'Thu'),
        ('Friday', 'Fri'),
        ('Good Fields', 'Good'),
        ('Bad Fields', 'Bad'),
        ('TI Games', 'TI'),
        ('SF Games', 'SF'),
        ('TI Weeknights', 'TI_Weeknight')
    ]

    for name, col in metrics:
        min_val = df[col].min()
        max_val = df[col].max()
        spread = max_val - min_val
        issue = "⚠️ HIGH" if spread > 3 else "✓ OK" if spread <= 2 else "- Med"
        print(f"{name:<20} {min_val:<6} {max_val:<6} {spread:<8} {issue}")

# Analyze key divisions
analyze_division('Majors')
analyze_division('Minors AAA')
