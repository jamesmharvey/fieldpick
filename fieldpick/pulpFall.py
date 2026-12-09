# Fall 2026 solver.
#
# Fall ball is Sunday-only, so the model is far simpler than spring: no cross-day
# constraints. HARD constraints, per division: each slot holds one game, each team
# plays exactly once per week, no self-play, opponent balance (no repeat matchup =
# within 1), home/away within 1, plus per-field ceilings (and a few [lo,hi] floors).
# FIELD BALANCE beyond those caps is a soft OBJECTIVE: `_field_penalties` minimizes
# each team's deviation from its fair-share [floor,ceil] at every field, and CBC gets
# as close as it can within the (generous) time limit — this is the soft "floor" a
# hard min can't be on scarce fields. Time-of-day balance is deliberately left out
# (collides with shared-coach time pins). Compute is cheap (once-a-day run), so the
# time limits are set high to let CBC drive the imbalance right down.
#
# Shared-coach conflicts are cross-division. A full all-divisions combined solve is
# too slow (the 10-team round-robins are rigid; coupling them all makes finding any
# feasible point hard for CBC). So most divisions are solved INDEPENDENTLY and fast,
# each deconflicting against the already-scheduled divisions; only the tightly
# mutually-coupled pair (Minors AA <-> Majors, via Majors_01's two AA coaches) is
# solved TOGETHER, with those shared coaches as MUTUAL "never at overlapping times"
# constraints. Juniors + Seniors (JR/SR shared slots) get their own combined solver.
#
# solve_combined([...]) handles both: a conflict whose both teams are in the current
# set becomes a mutual constraint; a conflict against an already-scheduled division
# becomes a one-sided "avoid its game times" constraint.

import logging
import math
import os
import sys
from collections import Counter, defaultdict

from pulp import LpProblem, LpMinimize, lpSum, value

from frametools import load_frame, save_frame, list_teams_for_division, assign_row, clear_division
from pulpFunctions import solveMe, NoFeasibleSolution

logging.basicConfig(format="%(asctime)s %(levelname)s\t%(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S", level=logging.INFO)
logger = logging.getLogger()

# CBC verbosity: stream node/bound/incumbent progress to stdout by DEFAULT so a long
# solve can be watched live; `--quiet` (or FALL_QUIET=1) silences it for tidy logs.
VERBOSE = "--quiet" not in sys.argv and not os.environ.get("FALL_QUIET")

# Solve schedule: independents first (each deconflicts against those already done),
# then the mutually-coupled pairs together. Two pairs must solve JOINTLY, not
# sequentially, because a shared coach couples two *midday, 3-hour* divisions: a
# sequential solve can pin one team's coach at (say) 11:00, and a 3h game there
# blocks nearly every slot of the partner division that week, forcing the paired
# team onto a single field all season (Upper Farm 06 / AAA 02 was the failure).
# AA+Majors are coupled the same way. Tee Ball conflicts stay sequential — TB is
# fixed at 09:00, so a TB conflict is just "avoid the morning", never a mutual pin.
SOLVE_PLAN = [["Tee Ball"], ["Lower Farm"], ["Upper Farm", "Minors AAA"],
              ["Rookie"], ["Minors AA", "Majors"]]

SC_TO_DIV = {"TeeBall": "Tee Ball", "LowerFarm": "Lower Farm", "UpperFarm": "Upper Farm",
             "Rookie": "Rookie", "AA": "Minors AA", "AAA": "Minors AAA", "Majors": "Majors",
             "Juniors": "Juniors", "Seniors": "Seniors"}

# Shared-coach team pairs (team codes only, no PII) live in the season config so
# the Analysis tab can share them without a circular import.
from inputs import COACH_CONFLICTS, B2B_OK_SETS, B2B_SAME_FIELD, PINS, RELAX_CONFLICTS  # noqa: E402

# COACH_CONFLICTS minus the pairs we're accepting as overlaps this season (RELAX_CONFLICTS,
# e.g. AAA_05's, so its pinned Tepper game is feasible). Used everywhere hard no-overlap is
# enforced; the full list still drives checks.py so accepted overlaps are visibly reported.
_RELAX_SET = {frozenset(p) for p in RELAX_CONFLICTS}
ACTIVE_CONFLICTS = [p for p in COACH_CONFLICTS if frozenset(p) not in _RELAX_SET]
PINNED_TEAMS = {p["team"] for p in PINS}

def _exempt_teams(present, scheduled_teams):
    """Teams in the current solve whose field placement is FORCED by an *active*
    shared-coach constraint — either the partner is in this same solve (mutual) or
    already scheduled (one-sided avoid-its-times). Those teams are EXEMPT from the
    soft field cap: their clustering is forced, not chosen, and capping them can go
    infeasible (the Upper Farm 06 / AAA 02 pin) or make CBC thrash. A team whose
    only conflict is with a division solved LATER is NOT exempt here — that conflict
    isn't binding yet, so capping it just keeps it spread (this is why Tee Ball,
    solved first, exempts nobody)."""
    present = set(present)
    exempt = set()
    if os.environ.get("FALL_NO_CONFLICTS"):
        return exempt
    for A, B in COACH_CONFLICTS:
        if A in present and (B in present or B in scheduled_teams):
            exempt.add(A)
        if B in present and (A in present or A in scheduled_teams):
            exempt.add(B)
    return exempt


def _time_limit(default, env=None):
    """CBC time cap per solve group. A phase-specific env (FALL_P1_LIMIT / FALL_P2_LIMIT)
    wins for that phase; else FALL_TIME_LIMIT overrides all phases; else the default.
    Phase-1 needs the big budget (it must reach coach-feasibility on the 22-team combined
    groups); phase-2 (early-start, warm-started + guard-reverted if it corrupts) can be short."""
    tl = (int(os.environ.get(env, "0")) if env else 0) or int(os.environ.get("FALL_TIME_LIMIT", "0"))
    return tl if tl > 0 else default


def _mins(t):
    h, m = (int(x) for x in t.split(":"))
    return h * 60 + m


def _div_of(code):
    return SC_TO_DIV[code.rsplit("_", 1)[0]]


# Field balance. Two kinds of caps per (division, field):
#   * a MAX on EVERY team (incl. shared-coach ones) so nobody clusters at one field
#     — e.g. two Majors teams with the same AA overlap shouldn't be 1 vs 6 at Balboa.
#     Generic fields: ceil(fair_share) + FIELD_FUDGE. Tight fields (FIELD_TIGHT): hi.
#   * a MIN, applied only to NON-exempt teams (a shared-coach team can be forced
#     *below* fair share when its coach's other game blocks this field's time slot,
#     so it is excused from the floor — but never from the ceiling).
# Generic fields get a max only (min would fight the round-robin). Fields requiring
# tighter balance get an explicit [lo, hi] two-sided target.
#
# Time-of-day is deliberately NOT capped: a team sharing a coach with another
# division is forced to avoid that team's game window, which can pin it into a
# single start time (e.g. Lower Farm's 11:00 slots) — a time cap there is then
# unsatisfiable. Times are also largely fixed by the matrix, so the payoff is low.
FIELD_FUDGE = 1        # non-exempt generic max = ceil(fair share) + 1
EXEMPT_FUDGE = 3       # shared-coach teams get a LOOSE ceiling (ceil(fair) + this),
                       # no floor: tight enough to stop extreme clustering (a team at
                       # 9/9 on one field), loose enough that CBC doesn't thrash.

# DOUBLE-BOOKED teams — those in 2+ shared-coach pairs. Two partners, often in different
# solve groups, can each pin such a team onto a single field most weeks, so ANY hard field
# ceiling risks infeasibility (capping the double-booked UpperFarm_06 once left UF+AAA with
# no integer solution at all). These keep the fully-uncapped treatment (= games); every
# other exempt team takes the EXEMPT_FUDGE ceiling. Leaving ALL ~20 exempt teams uncapped
# (the old blanket rule) instead let them concentrate and inflated field imbalance ~30->~80.
# Derived from COACH_CONFLICTS so it self-updates on roster edits — currently
# {AAA_05, AA_08, AA_12, Majors_01, UpperFarm_06}.
# derived from the ACTIVE (post-relax) conflicts, plus every pinned team — a pin forces
# a team's field placement just like a live conflict, so cap it loosely to avoid thrash.
UNCAPPED_FIELD_TEAMS = {t for t, c in Counter(
    x for pair in ACTIVE_CONFLICTS for x in pair).items() if c >= 2} | PINNED_TEAMS

# Per-division field targets: (lo, hi) two-sided, or (None, hi) max-only. Every
# non-exempt team plays <= hi (and >= lo when lo is set) games at that field.
# NOTE: a floor (lo) on a 1-slot-per-week field (Tepper) is a hard covering problem
# that makes CBC thrash, so Tepper is capped tight (max 2) but has no floor — a
# tight ceiling already spreads it well (each week's one game can't pile onto the
# same teams). The 2-slot fields (WSD3, the Jr/Sr fields) take a real [lo, hi].
FIELD_TIGHT = {
    # Majors Tepper CAN take a floor: its 2 exempt teams aren't forced off the 14:30
    # Tepper slot, so covering 8 non-exempt teams isn't the tight AAA-style problem.
    "Majors":     {"West Sunset - Field 3": (3, 4), "Tepper - Field 1": (1, 2)},
    "Minors AA":  {"Tepper - Field 1": (None, 2)},   # 12-team floor hangs CBC -> max only
    "Minors AAA": {"Tepper - Field 1": (None, 2)},
    "Juniors":    {"West Sunset - D2": (4, 5), "West Sunset - Field 1": (4, 5)},
    "Seniors":    {"West Sunset - D2": (4, 5), "West Sunset - Field 1": (4, 5)},
}

# Per-division fields whose FIELD_TIGHT [lo,hi] band is enforced HARD on EVERY team (exempt
# included), not just non-exempt. The field-importance order for Majors: WSD3 first,
# Tepper second — both above coach back-to-backs and above field balance everywhere else,
# so every Majors team plays WSD3 3-4 and Tepper 1-2, and the (soft) b2b + other-field
# objectives yield. Division-scoped because Tepper is shared: AA/AAA keep their max-only
# Tepper band (a hard floor there hangs CBC on 12 teams — see FIELD_TIGHT note).
HARD_TIGHT_FOR_ALL = {
    "Majors": {"West Sunset - Field 3", "Tepper - Field 1"},
}


def _balance(prob, plays, teams, slots, slot_value, games, fudge, tag, exempt=frozenset(),
             tight=None, hard_all_fields=frozenset()):
    if os.environ.get("FALL_NO_BALANCE"):
        return
    tight = tight or {}
    groups = defaultdict(list)
    for i in slots:
        groups[slot_value[i]].append(i)
    total = len(slots)
    for val, gslots in groups.items():
        safe = tag + "_" + "".join(ch for ch in str(val) if ch.isalnum())
        fair_hi = math.ceil(len(gslots) / total * games)
        if val in tight:
            lo, hi = tight[val]
        else:
            lo, hi = None, fair_hi + fudge
        # HARD_TIGHT_FOR_ALL fields (WSD3) get the two-sided [lo,hi] band enforced HARD on
        # EVERY team, exempt or not — the model ranks WSD3 balance above coach back-to-backs and
        # above field balance everywhere else, and back-to-back/other-field are soft, so a
        # hard band here makes them yield to it. Other tight fields keep exempt teams
        # uncapped (a hard cap there can over-constrain a coach-forced team; the soft penalty
        # holds them). Non-tight fields: exempt teams get a LOOSE ceiling (fair_hi +
        # EXEMPT_FUDGE, no floor) — an unbounded cap lets the ~20 exempt teams concentrate
        # and wrecks field balance — except the double-boxed UNCAPPED_FIELD_TEAMS, which two
        # partners can pin onto one field most weeks so any cap risks infeasibility.
        hard_all = val in hard_all_fields and val in tight
        exempt_hi = fair_hi + EXEMPT_FUDGE
        for t in teams:
            s = lpSum(plays(i, t, teams) for i in gslots)
            if hard_all:                                         # WSD3: [lo,hi] hard, all teams
                prob += (s <= hi, f"{safe}_max_{t}")
                prob += (s >= lo, f"{safe}_min_{t}")
            elif t in exempt and (t in UNCAPPED_FIELD_TEAMS or val in tight):
                prob += (s <= games, f"{safe}_emax_{t}")         # no real cap, no floor
            elif t in exempt:
                prob += (s <= exempt_hi, f"{safe}_emax_{t}")     # loose ceiling, no floor
            else:
                prob += (s <= hi, f"{safe}_max_{t}")
                if lo is not None:                               # floor (tight fields)
                    prob += (s >= lo, f"{safe}_min_{t}")


# Field-balance objective weights. Two tiers per team/field: tier 1 penalizes any
# deviation outside the fair-share [floor, ceil]; tier 2 penalizes deviation beyond
# ±1 of that range MUCH more (FAR_WEIGHT). A plain linear penalty parks all the
# unavoidable slack on the shared-coach teams as a few big outliers (5 at a 3-4
# field, etc.); the steep tier-2 makes CBC pay dearly for anything >1 off, so it
# flattens those big outliers first — pulling exempt teams into line with the rest
# wherever the coach constraints actually allow it.
FAR_WEIGHT = 12


EARLY_CUTOFF = 9 * 60 + 30   # 09:30 — "early start" = games at 08:00–09:30 (matches
                             # the analysis tab's Early Starts column)

# Teams that prefer afternoons: EXCLUDED from the early-start balance (not pulled
# toward a fair share of early games) and given a tiny reward for playing later. The
# weight is deliberately far below the balance weights (tier-1 = 1), so it only breaks
# ties — it never trades away field or early-start balance for another team.
AFTERNOON_TEAMS = {"Majors_01", "AAA_06", "Rookie_01"}
AFTERNOON_PREF_WEIGHT = 0.1

# Field balance is PRIMARY: it is weighted far above the early-start balance in the
# objective, so CBC never trades field balance away to improve early starts (which in
# turn outranks the tiny afternoon nudge). A soft lexicographic order: field, then
# early-start, then afternoon preference.
FIELD_PRIORITY = 10

# Lexicographic lock: phase 2 may let the (weighted) field penalty rise by at most this
# much above its phase-1 optimum while it optimizes early starts. ~5 team-field cells of
# slack — field stays essentially optimal, but early starts get real room to move.
FIELD_LOCK_SLACK = FIELD_PRIORITY * 5

# Shared-coach back-to-back penalty. Two of a coach's games within B2B_GAP minutes are
# a "back-to-back"; if the field transition isn't OK (_b2b_ok) it costs B2B_WEIGHT.
# ~100x a field cell, so back-to-back handling dominates field + early-start balance.
B2B_GAP = 30
B2B_WEIGHT = 1000

# Double-booked teams whose two teams sit at structurally incompatible fields/times, so
# their back-to-backs are largely UNAVOIDABLE (no shared field exists). Chasing them at
# full weight only makes CBC trade away field balance for a b2b it can't actually fix.
# Their penalty drops far below a single field cell (FIELD_PRIORITY = 10) so field
# balance always wins, but stays positive so a genuinely avoidable one still breaks as a
# tiebreaker for AAA_05 and AA_12.
B2B_WEIGHT_LOW = 5
LOW_B2B_TEAMS = {"AAA_05", "AA_12"}

# Majors_01/04 field priority: keep them tight on Tepper (hard band) and, instead of
# relaxing that, ALLOW their coaches' back-to-backs. Their b2b is therefore free (weight 0)
# so the tight Tepper placement never trades against a b2b penalty. The tradeoff is that this lets a couple of Coach08 (AA_11/Majors_04) Sundays land 0 min apart at
# different SF fields (an assistant covers the second start). Attempts to instead forbid the
# un-drivable ones (a hard <30-min-cross-field forbid, or penalizing them) all broke CBC's
# field-balance lock under the two hard Majors field bands — a real solver fragility; do NOT
# reintroduce a penalty/forbid here without revisiting that. `gap` kept for the callers.
B2B_ALLOWED_TEAMS = {"Majors_01", "Majors_04"}


def _b2b_weight(A, B, gap=None):
    """0 (free) if a coach's b2b is allowed outright (B2B_ALLOWED_TEAMS); B2B_WEIGHT_LOW for
    an unavoidable-b2b team (LOW_B2B_TEAMS); else the full B2B_WEIGHT."""
    if A in B2B_ALLOWED_TEAMS or B in B2B_ALLOWED_TEAMS:
        return 0
    return B2B_WEIGHT_LOW if (A in LOW_B2B_TEAMS or B in LOW_B2B_TEAMS) else B2B_WEIGHT


def _b2b_ok(fa, fb):
    """True if a coach can make a back-to-back between fields fa and fb (same field,
    same multi-diamond complex, or an allowed 30-min cross-region pair)."""
    return fa == fb or any({fa, fb} <= s for s in B2B_OK_SETS)


def _tiered_penalty(prob, count, fair, safe, far_weight=FAR_WEIGHT):
    """Deviation penalty for one team's `count` vs its `fair` share: tier 1 on any
    deviation outside [floor, ceil], plus (if far_weight) tier 2 on deviation beyond
    ±1 of it. far_weight=0 gives a pure LINEAR gradient (no cliff) — gentler on CBC's
    search, used for early-start balance so the big AA+Majors group stays tractable."""
    lo, hi = math.floor(fair), math.ceil(fair)
    tiers = [(lo, hi, 1)]
    if far_weight:
        tiers.append((lo - 1, hi + 1, far_weight))
    pens = []
    for k, (bl, bh, w) in enumerate(tiers):
        over = prob.add_variable(f"ov{k}_{safe}", lowBound=0)
        under = prob.add_variable(f"un{k}_{safe}", lowBound=0)
        prob += (over >= count - bh, f"ov{k}c_{safe}")
        prob += (under >= bl - count, f"un{k}c_{safe}")
        pens += [w * over, w * under]
    return pens


def _field_penalties(prob, plays, teams, slots, slot_value, tag):
    """SOFT field balance: penalize each team's deviation from its fair-share
    [floor, ceil] at every field, tiered (see _tiered_penalty). This is the 'floor'
    a hard min can't be (a hard floor on a scarce field hangs CBC). Applies to ALL
    teams, so the tier-2 weight targets exactly the big (mostly shared-coach) outliers."""
    if os.environ.get("FALL_NO_OBJECTIVE"):
        return []
    groups = defaultdict(list)
    for i in slots:
        groups[slot_value[i]].append(i)
    pens = []
    for val, gslots in groups.items():
        fair = 2 * len(gslots) / len(teams)          # team-appearances / teams
        safe = tag + "_" + "".join(ch for ch in str(val) if ch.isalnum())
        for t in teams:
            count = lpSum(plays(i, t, teams) for i in gslots)
            pens += _tiered_penalty(prob, count, fair, f"{safe}_{t}")
    return pens


def _earlystart_penalties(prob, plays, teams, early_slots, tag):
    """SOFT balance of who gets the early (08:00–09:30) games: penalize each team's
    early-start count deviating from its fair share, tiered like the field balance.
    Applies to ALL teams; a shared-coach team forced off the early slots by its
    partner's game time just can't be pulled in, and pays the (unavoidable) penalty."""
    if os.environ.get("FALL_NO_OBJECTIVE") or os.environ.get("FALL_NO_EARLY") or not early_slots:
        return []   # FALL_NO_EARLY skips phase 2 entirely (diagnostic: phase-1-only field)
    # fair share is over the teams that are actually balanced (afternoon-preference
    # teams excluded) so the balance target for the rest doesn't fight the preference.
    balanced = [t for t in teams if t not in AFTERNOON_TEAMS]
    fair = 2 * len(early_slots) / len(balanced) if balanced else 0
    pens = []
    for t in teams:
        count = lpSum(plays(i, t, teams) for i in early_slots)
        if t in AFTERNOON_TEAMS:                     # weak "prefer afternoons": a tiny
            pens.append(AFTERNOON_PREF_WEIGHT * count)  # nudge to fewer early games, no
        else:                                        # balance target imposed on them
            pens += _tiered_penalty(prob, count, fair, f"es{tag}_{t}", far_weight=0)  # linear
    return pens


def _overlaps(assign):
    """First ACTIVE_CONFLICTS pair with time-overlapping games in `assign`
    (team -> list of (week, start_min, end_min)), else None. Used to reject a
    phase-2 warm-start result that violates hard coach no-overlap (a documented
    CBC warm-start failure mode) and fall back to the valid phase-1 schedule."""
    for A, B in ACTIVE_CONFLICTS:
        for wa, sa, ea in assign.get(A, ()):
            for wb, sb, eb in assign.get(B, ()):
                if wa == wb and sa < eb and sb < ea:
                    return (A, B, wa)
    return None


def _seed_variables(sv, work, seed):
    """Map a saved schedule onto decision variables by physical slot, not row ID.

    Initial values are hints, never fixed bounds. A changed model may need CBC
    to repair or discard the candidate; ordinary solution validation still applies.
    """
    def slot(row):
        return (str(row["Date"])[:10], str(row["Full_Field"]), _mins(row["Start"]), _mins(row["End"]))

    assigned = seed[seed["Home_Team"].notna() & seed["Away_Team"].notna()
                    & (seed["Home_Team"] != "") & (seed["Away_Team"] != "")]
    games = {}
    for _, row in assigned.iterrows():
        key = slot(row)
        if key in games:
            raise ValueError(f"Seed contains multiple games in slot {key}")
        games[key] = (row["Home_Team"], row["Away_Team"])
    starts = []
    for i, row in work.iterrows():
        matchup = games.get(slot(row))
        if matchup is not None:
            key = (i, *matchup)
            if key not in sv:
                raise ValueError(f"Seed matchup {matchup} is not allowed in slot {slot(row)}")
            starts.append(key)
    if starts:
        for v in sv.values():
            v.setInitialValue(0)
        for key in starts:
            sv[key].setInitialValue(1)
    logger.info("Seeded %d game assignments from the saved schedule", len(starts))
    return bool(starts)


def _solve_balanced(prob, sv, work, field_pens, early_pens, b2b_pens=(), field_locks=(), validate=None, p2_default=3600):
    """Two-phase, warm-started solve that GUARANTEES a valid schedule.

    Phase 1 optimizes the PRIORITY objective — shared-coach back-to-back penalty
    (dominant) + field balance — giving a valid schedule good on both. Phase 2 warm-
    starts CBC from it, LOCKS that priority objective near its optimum, and optimizes
    early-start balance in the remaining freedom. Because CBC begins phase 2 holding a
    valid incumbent, a time-limit hit returns a valid schedule — never the fractional LP
    that used to sink the 22-team combined groups. Phase 1 must return a feasible
    integer solution before it can seed phase 2."""
    seed_path = os.environ.get("FALL_SEED_CALENDAR")
    warm = _seed_variables(sv, work, load_frame(seed_path)) if seed_path else False
    prio_pens = list(b2b_pens)
    if not (field_pens or early_pens or prio_pens):
        return solveMe(prob, work, msg=VERBOSE, time_limit=_time_limit(900), warm=warm)
    prio_obj = FIELD_PRIORITY * lpSum(field_pens) + lpSum(prio_pens)   # back-to-back + field
    # phase 1: priority objective (a real objective => no __dummy) -> optimal, valid
    prob += prio_obj if (field_pens or prio_pens) else lpSum(early_pens)
    solveMe(prob, work, msg=VERBOSE, time_limit=_time_limit(600, "FALL_P1_LIMIT"), warm=warm)
    phase1 = {v.name: v.varValue for v in prob.variables()}          # keep as a safety fallback
    for v in sv.values():
        if v.varValue is not None:
            v.setInitialValue(int(round(v.varValue)))
    # phase 2: LOCK the priority objective near its phase-1 optimum, then optimize EARLY
    # STARTS alone, warm-started. Back-to-back and field are constraints now, not
    # competitors, so CBC's whole phase-2 budget goes to early-start balance. The slack
    # is far below B2B_WEIGHT, so no back-to-back penalty can be introduced in phase 2.
    if (field_pens or prio_pens) and early_pens and not os.environ.get("FALL_SKIP_PHASE2"):
        cap = value(prio_obj) + FIELD_LOCK_SLACK
        logger.info("phase-1 priority penalty %.0f (b2b+field); locking <= %.0f, optimizing early starts",
                    value(prio_obj), cap)
        prob += (prio_obj <= cap, "lock_prio")
        # FREEZE each team's per-field game count at its phase-1 value. Field balance and
        # early-start are coupled (which field/time a team plays sets both), and optimizing
        # early-start otherwise spreads field off-by-1s (penalty-neutral, so the prio lock
        # can't stop it — measured: it undid 14 non-exempt field cells). With counts frozen,
        # phase 2 can only shuffle games in TIME (early<->late at the same field) and in
        # opponent/home-away, which is enough to fix early-start without touching field.
        for e, expr in enumerate(field_locks):
            prob += (expr == round(value(expr)), f"fieldlock_{e}")
        prob += lpSum(early_pens)
        # Keep phase 2 serial. solveMe checks every model constraint, and the
        # independent coach check below also catches omissions in model construction.
        try:
            solveMe(prob, work, msg=VERBOSE, time_limit=_time_limit(p2_default, "FALL_P2_LIMIT"), warm=True)
        except NoFeasibleSolution:
            logger.warning("Phase 2 returned no valid solution; restoring phase 1")
            for v in prob.variables():
                v.varValue = phase1[v.name]
    nonintegral = not all(v.varValue is not None and min(abs(v.varValue), abs(1 - v.varValue)) < 0.01
                          for v in sv.values())               # should not happen with a warm start
    coach_bad = validate() if validate is not None else None   # (A,B,week) if phase-2 broke a hard pair
    if nonintegral or coach_bad:
        why = "non-integral" if nonintegral else f"broke hard coach pair {coach_bad[0]}/{coach_bad[1]} in {coach_bad[2]}"
        logger.info(f"phase-2 result {why}; reverting to the valid phase-1 schedule")
        for v in prob.variables():
            v.varValue = phase1[v.name]
    still_bad = validate() if validate is not None else None
    if not prob.valid(1e-5):
        raise NoFeasibleSolution("SOLVE INVALID: fallback violates model constraints")
    if still_bad:
        raise NoFeasibleSolution(f"SOLVE INVALID: coach overlap after phase-1 fallback: {still_bad}")
    return prob


def apply_pins(prob, plays, div_teams, meta, slots_by_div):
    """Add each PIN as a hard constraint, for pins whose team is in THIS solve group.
    Sums the team's plays over the slots matching the pin (date/field/start) and
    constrains the count. Fails loudly (assert) if a pin matches no slots — that means
    the pin is stale (field/date/time not in the calendar) and would silently no-op."""
    if os.environ.get("FALL_NO_PINS"):
        return
    for pin in PINS:
        team = pin["team"]
        d = _div_of(team)
        if d not in div_teams or team not in div_teams[d]:
            continue
        teams = div_teams[d]
        matched = []
        for i in slots_by_div[d]:
            _, _, si, _ei, di, ff, st = meta[i]
            if "date" in pin and str(di)[:10] != pin["date"]:
                continue
            if "field" in pin and pin["field"] not in str(ff):
                continue
            if "start" in pin and st != pin["start"]:
                continue
            if "start_max" in pin and si > _mins(pin["start_max"]):
                continue
            matched.append(i)
        assert matched, f"PIN for {team} ({pin.get('why','')}) matched NO slots -- stale pin?"
        expr = lpSum(plays(i, team, teams) for i in matched)
        op, n = pin["op"], pin["n"]
        nm = ("pin_" + team + "_" + pin.get("date", "season") + "_" + pin.get("field", "")
              + "_" + pin.get("start", pin.get("start_max", ""))).replace(" ", "").replace(":", "").replace("-", "")
        if op == "==":
            prob += (expr == n, nm)
        elif op == ">=":
            prob += (expr >= n, nm)
        elif op == "<=":
            prob += (expr <= n, nm)
        else:
            raise ValueError(f"bad pin op {op}")
        logger.info(f"PIN: {team} {op} {n} over {len(matched)} slot(s) — {pin.get('why','')}")


def solve_combined(divisions, cFrame, tFrame):
    div_teams = {d: list_teams_for_division(d, tFrame) for d in divisions}
    work = cFrame[cFrame["Intended_Division"].isin(divisions)].copy()
    weeks = sorted(work["Week_Name"].unique())

    # teams whose field cap we skip because an active shared-coach constraint
    # already forces their placement (partner here or already scheduled)
    done = cFrame[cFrame["Division"].notna()]
    scheduled_teams = set(done["Home_Team"]) | set(done["Away_Team"])
    all_teams = [t for ts in div_teams.values() for t in ts]
    exempt_teams = _exempt_teams(all_teams, scheduled_teams)
    # co-location teams (Coach15) get concentrated onto 1-2 diamonds by the soft co-location
    # pre-bias, so they can't also meet field balance — exempt them from it.
    colocate = {t for pair in B2B_SAME_FIELD for t in pair if t in all_teams}
    exempt_teams = set(exempt_teams) | colocate

    meta = {}
    slots_by_div = defaultdict(list)
    slots_by_div_week = defaultdict(list)
    for i, r in work.iterrows():
        d, w = r["Intended_Division"], r["Week_Name"]
        meta[i] = (d, w, _mins(r["Start"]), _mins(r["End"]), r["Date"], r["Full_Field"], r["Start"])
        slots_by_div[d].append(i)
        slots_by_div_week[(d, w)].append(i)

    prob = LpProblem("fall_" + "_".join(d.replace(" ", "") for d in divisions), LpMinimize)
    sv = {(i, j, k): prob.add_variable(f"S_{i}_{j}_{k}", cat="Binary")
          for i, (d, *_r) in meta.items()
          for j in div_teams[d] for k in div_teams[d] if j != k}

    def plays(i, t, teams):
        return (lpSum(sv[i, t, k] for k in teams if k != t)
                + lpSum(sv[i, k, t] for k in teams if k != t))

    # HARD requirements + balance, per division. Field and early-start penalties are
    # kept separate so a too-hard full objective can fall back to field-only.
    field_pens, early_pens, field_locks = [], [], []
    for d in divisions:
        teams, dslots = div_teams[d], slots_by_div[d]
        for i in dslots:
            prob += lpSum(sv[i, j, k] for j in teams for k in teams if j != k) == 1, f"slot_{i}"
        for w in weeks:
            for t in teams:
                ws = slots_by_div_week[(d, w)]
                if ws:
                    prob += lpSum(plays(i, t, teams) for i in ws) == 1, f"once_{d}_{w}_{t}".replace(" ", "")
        for a in range(len(teams)):
            for b in range(a + 1, len(teams)):
                ta, tb = teams[a], teams[b]
                prob += lpSum(sv[i, ta, tb] + sv[i, tb, ta] for i in dslots) <= 1, f"face_{ta}_{tb}"
        for t in teams:
            home = lpSum(sv[i, t, k] for i in dslots for k in teams if k != t)
            away = lpSum(sv[i, k, t] for i in dslots for k in teams if k != t)
            prob += home - away <= 1, f"ha_hi_{t}"
            prob += away - home <= 1, f"ha_lo_{t}"
        # field-balance caps (ceiling on all teams, floor on non-exempt). Time-of-day
        # is intentionally NOT capped (collides with shared-coach time restrictions).
        _balance(prob, plays, teams, dslots, {i: meta[i][5] for i in dslots}, 9,
                 FIELD_FUDGE, "fld" + d.replace(" ", ""), exempt=exempt_teams,
                 tight=FIELD_TIGHT.get(d, {}), hard_all_fields=HARD_TIGHT_FOR_ALL.get(d, set()))
        field_pens += _field_penalties(prob, plays, teams, dslots,
                                       {i: meta[i][5] for i in dslots}, "fld" + d.replace(" ", ""))
        early = [i for i in dslots if meta[i][2] <= EARLY_CUTOFF]   # meta[i][2] = _mins(Start)
        early_pens += _earlystart_penalties(prob, plays, teams, early, d.replace(" ", ""))
        # per-team-per-field game-count expressions, to FREEZE field distribution in phase 2
        by_field = defaultdict(list)
        for i in dslots:
            by_field[meta[i][5]].append(i)
        for t in teams:
            for islots in by_field.values():
                field_locks.append(lpSum(plays(i, t, teams) for i in islots))

        # Tepper home/away balance: of a team's Tepper games, home and away within 1
        # — Tepper (Treasure Island) access is worth splitting evenly. Applies to
        # EVERY team incl. shared-coach ones: home vs away is just the designation
        # within an already-fixed timeslot, so it can't create a coach-time conflict.
        tep = [i for i in dslots if meta[i][5] == "Tepper - Field 1"]
        if tep and not os.environ.get("FALL_NO_HA"):
            for t in teams:
                th = lpSum(sv[i, t, k] for i in tep for k in teams if k != t)
                ta = lpSum(sv[i, k, t] for i in tep for k in teams if k != t)
                prob += th - ta <= 1, f"tepHA_hi_{t}"
                prob += ta - th <= 1, f"tepHA_lo_{t}"

    # League-request PINS (hard): force AA_07/AAA_05/AAA_02/etc. requests + protected
    # dates into the solve so a re-solve reproduces them and CBC works the coach cascade.
    apply_pins(prob, plays, div_teams, meta, slots_by_div)

    # Coach conflicts: hard no-overlap, hard same-field for the two co-located coaches,
    # and a heavy soft penalty (b2b_pens) for other tight back-to-backs at bad fields.
    b2b_pens = []
    if not os.environ.get("FALL_NO_CONFLICTS"):
        scheduled = cFrame[cFrame["Division"].notna()]

        def forbid_overlap(team, tdiv, other):
            og = scheduled[(scheduled["Home_Team"] == other) | (scheduled["Away_Team"] == other)]
            if og.empty:
                return
            spans = [(g["Date"], _mins(g["Start"]), _mins(g["End"])) for _, g in og.iterrows()]
            for i in slots_by_div[tdiv]:
                _, _, si, ei, di, _f, _t = meta[i]
                if any(di == gd and si < ge and gs < ei for gd, gs, ge in spans):
                    prob.addConstraint(plays(i, team, div_teams[tdiv]) == 0, f"ext_{team}_{other}_{i}")

        def b2b_ext(team, tdiv, other):
            """Penalty terms for `team`'s slots that form a tight, bad back-to-back with
            already-scheduled `other` (overlaps are forbidden separately). _b2b_weight is 0
            for allowed coaches (their b2b is free) and skipped, hence the `if w`."""
            og = scheduled[(scheduled["Home_Team"] == other) | (scheduled["Away_Team"] == other)]
            terms = []
            for _, gr in og.iterrows():
                gd, gs, ge, gf = gr["Date"], _mins(gr["Start"]), _mins(gr["End"]), gr["Full_Field"]
                for i in slots_by_div[tdiv]:
                    _, _, si, ei, di, fi, _t = meta[i]
                    if di != gd:
                        continue
                    gap = si - ge if si >= ge else (gs - ei if gs >= ei else None)
                    if gap is not None and gap <= B2B_GAP and not _b2b_ok(fi, gf):
                        w = _b2b_weight(team, other, gap)
                        if w:
                            terms.append(w * plays(i, team, div_teams[tdiv]))
            return terms

        for A, B in ACTIVE_CONFLICTS:
            dA, dB = _div_of(A), _div_of(B)
            inA = dA in div_teams and A in div_teams[dA]
            inB = dB in div_teams and B in div_teams[dB]
            if inA and inB:  # both here now: hard no-overlap + joint soft b2b penalty
                for w in weeks:
                    for s1 in slots_by_div_week[(dA, w)]:
                        for s2 in slots_by_div_week[(dB, w)]:
                            o1, o2, e1, e2 = meta[s1][2], meta[s2][2], meta[s1][3], meta[s2][3]
                            if o1 < e2 and o2 < e1:   # overlap -> forbid
                                prob += (plays(s1, A, div_teams[dA]) + plays(s2, B, div_teams[dB]) <= 1,
                                         f"co_{A}_{B}_{s1}_{s2}")
                                continue
                            gap = o1 - e2 if o1 >= e2 else o2 - e1
                            if gap <= B2B_GAP and not _b2b_ok(meta[s1][5], meta[s2][5]):
                                weight = _b2b_weight(A, B, gap)
                                if weight:   # 0 for allowed coaches -> their b2b is free
                                    z = prob.add_variable(f"b2b_{A}_{B}_{s1}_{s2}", lowBound=0)
                                    prob += z >= (plays(s1, A, div_teams[dA])
                                                  + plays(s2, B, div_teams[dB]) - 1)
                                    b2b_pens.append(weight * z)
            elif inA:  # B already scheduled elsewhere
                forbid_overlap(A, dA, B)
                b2b_pens += b2b_ext(A, dA, B)
            elif inB:  # A already scheduled elsewhere
                forbid_overlap(B, dB, A)
                b2b_pens += b2b_ext(B, dB, A)

        # Co-location coaches (Coach15) — a HEAVY PENALTY, not hard. Pre-bias the first-
        # solved team onto the shared fields; the partner then co-locates via the general
        # back-to-back penalty above (both are ordinary COACH_CONFLICTS pairs too).
        for (t1, t2), fields in B2B_SAME_FIELD.items():
            d1 = _div_of(t1)
            if d1 in div_teams and t1 in div_teams[d1]:
                for i in slots_by_div[d1]:
                    if meta[i][5] not in fields:
                        b2b_pens.append(B2B_WEIGHT * plays(i, t1, div_teams[d1]))

    n_co = sum(1 for c in prob.constraints() if c.name.startswith("co_"))
    n_a2 = sum(1 for c in prob.constraints() if "AAA_02" in c.name and "UpperFarm_06" in c.name and c.name.startswith("co_"))
    logger.info("CONSTRAINT DEBUG [%s]: %d co_ no-overlap constraints total, %d for AAA_02/UpperFarm_06",
                "+".join(divisions), n_co, n_a2)

    def _validate():
        assign = {}
        for (i, j, k), v in sv.items():
            if v.varValue and v.varValue > 0.5:
                w, s, e = meta[i][1], meta[i][2], meta[i][3]
                assign.setdefault(j, []).append((w, s, e))
                assign.setdefault(k, []).append((w, s, e))
        for _, r in cFrame[cFrame["Division"].notna()].iterrows():   # earlier-solved groups (cross-group pairs)
            for t in (r["Home_Team"], r["Away_Team"]):
                if t and str(t) != "nan":
                    assign.setdefault(t, []).append((r["Week_Name"], _mins(r["Start"]), _mins(r["End"])))
        return _overlaps(assign)   # (A,B,week) if a hard pair overlaps, else None

    # Combined groups get longer for optional early-start optimization. Hard
    # coach feasibility is required in phase 1; phase 2 cannot repair a missing incumbent.
    prob = _solve_balanced(prob, sv, work, field_pens, early_pens, b2b_pens, field_locks,
                           validate=_validate, p2_default=(3600 if len(divisions) > 1 else 300))
    for d in divisions:
        clear_division(cFrame, d)
    n = 0
    for (i, j, k), v in sv.items():
        if v.varValue and v.varValue > 0.5:
            assign_row(cFrame, i, meta[i][0], j, k, safe=False)
            n += 1
    logger.info(f"{' + '.join(divisions)}: assigned {n} games")
    return cFrame


def solve_jr_sr(cFrame, tFrame):
    """Juniors (4) + Seniors (4) share the 'Juniors/Seniors' slots. Each week's 4
    slots hold 2 Juniors games + 2 Seniors games; Jrs play only Jrs, Srs only Srs.
    Solved together because they compete for the same slots. (4 teams / 9 games =
    each pair plays 3 times.)"""
    jr = list_teams_for_division("Juniors", tFrame)
    sr = list_teams_for_division("Seniors", tFrame)
    div_of_team = {**{t: "Juniors" for t in jr}, **{t: "Seniors" for t in sr}}
    done = cFrame[cFrame["Division"].notna()]
    scheduled_teams = set(done["Home_Team"]) | set(done["Away_Team"])
    exempt_teams = _exempt_teams(jr + sr, scheduled_teams)  # e.g. Juniors_03 (vs Majors_09)
    work = cFrame[cFrame["Intended_Division"] == "Juniors/Seniors"].copy()
    weeks = sorted(work["Week_Name"].unique())
    meta = {}
    slots_by_week = defaultdict(list)
    for i, r in work.iterrows():
        meta[i] = (r["Week_Name"], _mins(r["Start"]), _mins(r["End"]), r["Date"], r["Full_Field"], r["Start"])
        slots_by_week[r["Week_Name"]].append(i)

    prob = LpProblem("fall_JrSr", LpMinimize)
    jr_pairs = [(j, k) for j in jr for k in jr if j != k]
    sr_pairs = [(j, k) for j in sr for k in sr if j != k]
    sv = {(i, j, k): prob.add_variable(f"S_{i}_{j}_{k}", cat="Binary")
          for i in meta for (j, k) in jr_pairs + sr_pairs}
    allslots = list(meta)

    def plays(i, t, teamset):
        return (lpSum(sv[i, t, k] for k in teamset if k != t)
                + lpSum(sv[i, k, t] for k in teamset if k != t))

    for i in meta:                                        # one game per slot (Jr or Sr)
        prob += lpSum(sv[i, j, k] for (j, k) in jr_pairs + sr_pairs) == 1, f"slot_{i}"
    for w in weeks:                                       # each team once per week
        ws = slots_by_week[w]
        for t in jr:
            prob += lpSum(plays(i, t, jr) for i in ws) == 1, f"jr_once_{w}_{t}"
        for t in sr:
            prob += lpSum(plays(i, t, sr) for i in ws) == 1, f"sr_once_{w}_{t}"
    field_pens, early_pens, field_locks = [], [], []
    for teams in (jr, sr):                                # opponent + home/away balance within 1
        for a in range(len(teams)):
            for b in range(a + 1, len(teams)):
                ta, tb = teams[a], teams[b]
                fc = lpSum(sv[i, ta, tb] + sv[i, tb, ta] for i in allslots)
                prob += fc <= 3, f"facemax_{ta}_{tb}"
                prob += fc >= 2, f"facemin_{ta}_{tb}"
        for t in teams:
            home = lpSum(sv[i, t, k] for i in allslots for k in teams if k != t)
            away = lpSum(sv[i, k, t] for i in allslots for k in teams if k != t)
            prob += home - away <= 1, f"ha_hi_{t}"
            prob += away - home <= 1, f"ha_lo_{t}"
        div = "Juniors" if teams is jr else "Seniors"
        tag = "JrSr" + ("Jr" if teams is jr else "Sr")
        _balance(prob, plays, teams, allslots, {i: meta[i][4] for i in allslots}, 9,
                 FIELD_FUDGE, "fld" + tag, exempt=exempt_teams, tight=FIELD_TIGHT.get(div, {}),
                 hard_all_fields=HARD_TIGHT_FOR_ALL.get(div, set()))
        field_pens += _field_penalties(prob, plays, teams, allslots,
                                       {i: meta[i][4] for i in allslots}, "fld" + tag)
        early = [i for i in allslots if meta[i][1] <= EARLY_CUTOFF]   # meta[i][1] = _mins(Start)
        early_pens += _earlystart_penalties(prob, plays, teams, early, tag)
        by_field = defaultdict(list)                      # freeze field distribution in phase 2
        for i in allslots:
            by_field[meta[i][4]].append(i)               # Jr/Sr meta[i][4] = Full_Field
        for t in teams:
            for islots in by_field.values():
                field_locks.append(lpSum(plays(i, t, teams) for i in islots))
        # time-of-day caps omitted (see solve_combined) — they fight shared-coach
        # time restrictions and Jr/Sr times are fixed by the shared slot matrix.

    b2b_pens = []
    if not os.environ.get("FALL_NO_CONFLICTS"):           # coach vs already-scheduled (e.g. Juniors_03/Majors_09)
        scheduled = cFrame[cFrame["Division"].notna()]
        for A, B in ACTIVE_CONFLICTS:
            for team, other in ((A, B), (B, A)):
                d = _div_of(team)
                if d not in ("Juniors", "Seniors") or team not in div_of_team:
                    continue
                teamset = jr if d == "Juniors" else sr
                og = scheduled[(scheduled["Home_Team"] == other) | (scheduled["Away_Team"] == other)]
                if og.empty:
                    continue
                spans = [(g["Date"], _mins(g["Start"]), _mins(g["End"])) for _, g in og.iterrows()]
                for i in allslots:
                    _, si, ei, di, _f, _t = meta[i]
                    if any(di == gd and si < ge and gs < ei for gd, gs, ge in spans):
                        prob.addConstraint(plays(i, team, teamset) == 0, f"ext_{team}_{other}_{i}")
                for _, gr in og.iterrows():                # heavy penalty for a tight, bad back-to-back
                    gd, gs, ge, gf = gr["Date"], _mins(gr["Start"]), _mins(gr["End"]), gr["Full_Field"]
                    for i in allslots:
                        _, si, ei, di, fi, _t = meta[i]
                        if di != gd:
                            continue
                        gap = si - ge if si >= ge else (gs - ei if gs >= ei else None)
                        if gap is not None and gap <= B2B_GAP and not _b2b_ok(fi, gf):
                            b2b_pens.append(B2B_WEIGHT * plays(i, team, teamset))

    if not os.environ.get("FALL_NO_PINS"):   # honor PINS for Jr/Sr teams -- apply_pins() can't
        for pin in PINS:                     # bind this solver's 6-field meta, so inline it here
            t = pin["team"]
            if _div_of(t) not in ("Juniors", "Seniors") or t not in div_of_team:
                continue
            teamset = jr if _div_of(t) == "Juniors" else sr
            matched = []
            for i in allslots:
                _w, si, _ei, di, ff, st = meta[i]
                if "date" in pin and str(di)[:10] != pin["date"]:
                    continue
                if "field" in pin and pin["field"] not in str(ff):
                    continue
                if "start" in pin and st != pin["start"]:
                    continue
                if "start_max" in pin and si > _mins(pin["start_max"]):
                    continue
                matched.append(i)
            assert matched, f"JrSr PIN for {t} ({pin.get('why','')}) matched NO slots -- stale?"
            expr = lpSum(plays(i, t, teamset) for i in matched)
            op, n = pin["op"], pin["n"]
            nm = ("jrsrpin_" + t + pin.get("date", "") + pin.get("start", "")).replace(":", "").replace("-", "")
            prob += (((expr == n) if op == "==" else (expr >= n) if op == ">=" else (expr <= n)), nm)
            logger.info(f"JrSr PIN: {t} {op} {n} over {len(matched)} slot(s) — {pin.get('why','')}")

    def _validate():
        assign = {}
        for (i, j, k), v in sv.items():
            if v.varValue and v.varValue > 0.5:
                w, s, e = meta[i][0], meta[i][1], meta[i][2]     # Jr/Sr meta: (Week, start, end, ...)
                assign.setdefault(j, []).append((w, s, e))
                assign.setdefault(k, []).append((w, s, e))
        for _, r in cFrame[cFrame["Division"].notna()].iterrows():
            for t in (r["Home_Team"], r["Away_Team"]):
                if t and str(t) != "nan":
                    assign.setdefault(t, []).append((r["Week_Name"], _mins(r["Start"]), _mins(r["End"])))
        return _overlaps(assign)   # (A,B,week) if a hard pair overlaps, else None

    prob = _solve_balanced(prob, sv, work, field_pens, early_pens, b2b_pens, field_locks,
                           validate=_validate, p2_default=600)
    clear_division(cFrame, "Juniors")
    clear_division(cFrame, "Seniors")
    n = 0
    for (i, j, k), v in sv.items():
        if v.varValue and v.varValue > 0.5:
            assign_row(cFrame, i, div_of_team[j], j, k, safe=False)
            n += 1
    logger.info(f"Juniors/Seniors: assigned {n} games")
    return cFrame


if __name__ == "__main__":
    cFrame = load_frame("data/calendar.pkl")
    tFrame = load_frame("data/teams.pkl")
    # Start from a clean slate: a calendar left assigned by a prior run would make
    # _exempt_teams treat later-solved divisions as "already scheduled" and wrongly
    # exempt teams (e.g. Majors_09 vs the not-yet-solved Juniors_03). run.sh always
    # regenerates the calendar first, but clear here too so a bare re-run is safe.
    for _d in sorted(set(cFrame["Intended_Division"].dropna())):
        for _sub in _d.split("/"):            # "Juniors/Seniors" -> Juniors, Seniors
            clear_division(cFrame, _sub)
    for group in SOLVE_PLAN:
        cFrame = solve_combined(group, cFrame, tFrame)
    cFrame = solve_jr_sr(cFrame, tFrame)
    save_frame(cFrame, "calendar.pkl")
