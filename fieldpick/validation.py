"""Independent checks for edited schedules; never invokes the optimizer."""
from collections import Counter
from itertools import combinations
import math


def opponent_problems(games, teams_expected, games_expected):
    teams = set(games['Home_Team']) | set(games['Away_Team'])
    counts = Counter(tuple(sorted((r.Home_Team, r.Away_Team)))
                     for r in games.itertuples())
    low = games_expected // (teams_expected - 1)
    high = math.ceil(games_expected / (teams_expected - 1))
    problems = []
    if any(a == b for a, b in counts):
        problems.append('team scheduled against itself')
    bad = [(a, b, counts[a, b]) for a, b in combinations(sorted(teams), 2)
           if not low <= counts[a, b] <= high]
    if bad:
        problems.append(f'opponent counts outside {low}..{high}: {bad}')
    return problems


def field_problems(games):
    """Half-open game intervals: adjacent games are allowed, overlaps are not."""
    problems = []
    for (date, field), group in games.groupby(['Date', 'Full_Field'], dropna=False):
        intervals = []
        for idx, row in group.iterrows():
            try:
                def minutes(value):
                    h, m = map(int, str(value).split(':'))
                    if not (0 <= h < 24 and 0 <= m < 60):
                        raise ValueError
                    return 60 * h + m
                start, end = minutes(row.Start), minutes(row.End)
                if start >= end:
                    raise ValueError
            except (ValueError, TypeError):
                problems.append(f'invalid field time at slot {idx}')
                continue
            intervals.append((start, end, idx))
        for (start, end, idx), (other_start, other_end, other_idx) in combinations(intervals, 2):
            if start < other_end and other_start < end:
                problems.append(f'field overlap {date} {field}: slots {idx}/{other_idx}')
    return problems
