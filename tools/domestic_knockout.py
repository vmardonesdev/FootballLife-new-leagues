"""Single-leg advanced knockout plans and the dormant native graph payload."""

from functools import lru_cache

from domestic_participants import select_participants

MAX_CLUBS = 48
MAX_ROUND_TIES = 16
MAX_ROUNDS = 6


def plan_knockout(count):
    """Source references are one-based entrants and then successive tie winners."""
    if type(count) is not int or not 2 <= count <= MAX_CLUBS:
        raise ValueError("Advanced knockout requires 2–48 participants")
    # Mirror seeds whenever the bracket doubles. Missing bottom seeds give the
    # first entrants byes and spread those byes across the bracket.
    seeds = [1, 2]
    while len(seeds) < count:
        mirror = 2 * len(seeds) + 1
        seeds = [slot for seed in seeds for slot in (seed, mirror - seed)]
    slots = [seed if seed <= count else 0 for seed in seeds]
    rounds, next_winner = [], count + 1
    while len(slots) > 1:
        ties, advancing = [], []
        for home, away in zip(slots[::2], slots[1::2]):
            if home and away:
                ties.append([home, away])
                advancing.append(next_winner)
                next_winner += 1
            else:
                advancing.append(home or away)
        if len(ties) > MAX_ROUND_TIES:
            raise ValueError("Advanced knockout exceeds 16 ties per round")
        rounds.append({"entrants": len(slots) - slots.count(0), "byes": slots.count(0), "ties": ties})
        slots = advancing
    return {"rounds": rounds, "matches": next_winner - count - 1}


def plan_cohort_knockout(cohorts):
    """Plan from (selected count, one-based entry round) in division order."""
    if any(type(size) is not int or size < 1 for size, _ in cohorts):
        raise ValueError("Knockout division cohorts must contain at least one club")
    count = sum(size for size, _ in cohorts)
    if not 2 <= count <= MAX_CLUBS:
        raise ValueError("Advanced knockout requires 2–48 participants")
    if any(type(stage) is not int or not 1 <= stage <= MAX_ROUNDS for _, stage in cohorts):
        raise ValueError("Knockout entry_round must be between 1 and 6")
    if all(stage == 1 for _, stage in cohorts):
        return plan_knockout(count)

    incoming = [[] for _ in range(MAX_ROUNDS)]
    ref = 1
    for size, stage in cohorts:
        incoming[stage - 1].extend(range(ref, ref + size))
        ref += size
    last_entry = max(stage for _, stage in cohorts) - 1

    # A maximal round can leave too few clubs to play before the next cohort
    # arrives. Find the shortest complete sequence, preferring earlier ties.
    @lru_cache(maxsize=None)
    def solve(stage, survivors):
        if stage > last_entry and survivors == 1:
            return ()
        if stage == MAX_ROUNDS:
            return None
        field = survivors + len(incoming[stage])
        best = None
        for ties in range(min(field // 2, MAX_ROUND_TIES), 0, -1):
            tail = solve(stage + 1, field - ties)
            if tail is not None and (best is None or 1 + len(tail) < len(best)):
                best = (ties, *tail)
        return best

    sizes = solve(0, 0)
    if sizes is None:
        raise ValueError("Knockout entry rounds cannot finish within 6 played rounds and 16 ties per round")
    rounds, advancing, next_winner = [], [], count + 1
    for arrivals, size in zip(incoming, sizes):
        # Carryovers precede new arrivals. The first references receive byes.
        field = advancing + arrivals
        byes = len(field) - 2 * size
        ties = [[home, away] for home, away in zip(field[byes:byes + size], reversed(field[byes + size:]))]
        rounds.append({"entrants": len(field), "byes": byes, "incoming": len(arrivals), "ties": ties})
        advancing = field[:byes] + list(range(next_winner, next_winner + size))
        next_winner += size
    return {"rounds": rounds, "matches": next_winner - count - 1}


def knockout_payload(cup, owners, reg, edition, current, previous=None):
    """Resolve same-edition cohorts and bind the graph to its staged owner."""
    if cup.get("format") != "knockout" or not cup.get("divisions"):
        raise ValueError("Knockout requires a planned format and divisions")
    owner = owners.get(reg, {})
    original = cup["ownership"] == "customized-original"
    cid = owner.get("cid")
    if (owner.get("code") != cup["code"] or owner.get("suppress_stock") is not original
            or type(reg) is not int or not 1 <= reg <= 1023
            or type(cid) is not int or not 1 <= cid <= 1023
            or (original and (reg, cid) != (cup["reg"], cup["cid"]))):
        raise ValueError("Advanced knockout does not match its staged owner")
    if type(edition) is not int or not 1 <= edition <= 0xffffffff:
        raise ValueError("Invalid knockout edition")
    cohorts = select_participants(cup["divisions"], edition, current, previous)
    clubs = [club for _, cohort in cohorts for club in cohort]
    if any(club >= (1 << 18) for club in clubs):
        raise ValueError("Knockout participant ID exceeds the native handle range")
    entry_rounds = [division.get("entry_round", 1) for division in cup["divisions"]]
    bracket = plan_cohort_knockout([(len(cohort), stage) for (_, cohort), stage in zip(cohorts, entry_rounds)])
    if cup.get("knockout") != bracket:
        raise ValueError("Knockout graph does not match the planned field")
    staggered = any(stage > 1 for stage in entry_rounds)
    words = [2 if staggered else 1, cid, reg, edition, len(clubs), *clubs]
    if staggered:
        words.extend(stage for (_, cohort), stage in zip(cohorts, entry_rounds) for _ in cohort)
    for stage in bracket["rounds"]:
        words.append(len(stage["ties"]))
        words.extend(ref for pair in stage["ties"] for ref in pair)
    return words
