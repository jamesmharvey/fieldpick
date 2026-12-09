"""Bounded four-team CBC example; no private data, local files or publishing."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'fieldpick'))
from itertools import combinations
from pulp import LpProblem, LpMinimize, lpSum
from pulpFunctions import solveMe

teams = ['A', 'B', 'C', 'D']
pairs = list(combinations(teams, 2))
weeks = range(1, 4)
model = LpProblem('example_round_robin', LpMinimize)
games = {(w,a,b): model.add_variable(f'game_{w}_{a}_{b}', cat='Binary')
         for w in weeks for a,b in pairs}
for a,b in pairs:
    model += lpSum(games[w,a,b] for w in weeks) == 1
for w in weeks:
    for team in teams:
        model += lpSum(games[w,a,b] for a,b in pairs if team in (a,b)) == 1
solveMe(model, None, time_limit=10)
for (w,a,b), variable in games.items():
    if variable.value() > .5:
        print(f'Week {w}: {a} vs {b}')
