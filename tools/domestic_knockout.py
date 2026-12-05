"""Single-leg advanced knockout plans and the dormant native graph payload."""

from domestic_participants import select_participants

MAX_CLUBS = 48
MAX_ROUND_TIES = 16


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
    bracket = plan_knockout(len(clubs))
    if cup.get("knockout") != bracket:
        raise ValueError("Knockout graph does not match the planned field")
    words = [1, cid, reg, edition, len(clubs), *clubs]
    for stage in bracket["rounds"]:
        words.append(len(stage["ties"]))
        words.extend(ref for pair in stage["ties"] for ref in pair)
    return words
