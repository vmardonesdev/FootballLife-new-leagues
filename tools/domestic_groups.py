"""Offline group-stage planning for advanced domestic cups."""

from hashlib import sha256

from domestic_knockout import TIES_PER_KIND, cup_participants, knockout_round_words, plan_knockout
from domestic_rules import draw_settings

GROUP_SIZE = 4
MAX_GROUPS = 16
MAX_GROUP_ENTRANTS = 64


def plan_groups(config, count):
    if not isinstance(config, dict):
        raise ValueError("Group stage configuration is required")
    if config.keys() & {"groups", "size"}:
        raise ValueError("V1 derives the group count from the field and fixes four clubs per group. "
                         "Remove groups/size and choose qualifiers and round-robin cycles.")
    if set(config) != {"legs", "qualifiers"}:
        raise ValueError("Group stage requires legs and qualifiers")
    legs, qualifiers = config["legs"], config["qualifiers"]
    if (type(count) is not int or count < GROUP_SIZE or count > MAX_GROUP_ENTRANTS
            or count % GROUP_SIZE):
        raise ValueError(f"Group-stage field must be a multiple of four between 4 and "
                         f"{MAX_GROUP_ENTRANTS} clubs")
    groups, size = count // GROUP_SIZE, GROUP_SIZE
    if (type(legs) is not int or type(qualifiers) is not int or legs not in (1, 2)
            or qualifiers not in (1, 2) or groups * qualifiers < 2):
        raise ValueError("Invalid group legs, qualifiers or knockout field")
    knockout = plan_knockout(groups * qualifiers)
    group_matches = groups * size * (size - 1) // 2 * legs
    return {"group_count": groups, "group_matchdays": (size - 1 + size % 2) * legs,
            "group_matches": group_matches, "group_peak_daily_matches": groups * (size // 2),
            "knockout_dates": len(knockout["rounds"]),
            "knockout_kinds": sum((len(r["ties"]) + TIES_PER_KIND - 1) // TIES_PER_KIND
                                  for r in knockout["rounds"]),
            "total_matches": group_matches + knockout["matches"],
            "group_base_regulations": 1, "group_replica_rows": groups, "knockout": knockout}


def draw_group_clubs(divisions, spec):
    """Return groups of four under one of the frozen V1 deterministic contracts.

    `divisions` is a list of (regulation, strongest-first club list). Seeded
    pots use that existing entry/table order; no strength value is invented.
    """
    settings = draw_settings(spec, format="groups_knockout")
    clubs = [club for _, roster in divisions for club in roster]
    if (not clubs or len(clubs) > MAX_GROUP_ENTRANTS or len(clubs) % GROUP_SIZE
            or len(clubs) != len(set(clubs))
            or any(type(club) is not int or club <= 0 for club in clubs)):
        raise ValueError("Group draw requires a unique field divisible by four")
    groups = len(clubs) // GROUP_SIZE
    method = settings["method"]
    if method == "random":
        seed = settings["seed"]
        ordered = sorted(clubs, key=lambda club: (
            sha256(f"group:{seed}:{club}".encode()).digest(), club))
        return [ordered[g::groups] for g in range(groups)]
    if method == "seeded":
        pots = [clubs[i:i + groups] for i in range(0, len(clubs), groups)]
        if len(pots) != 4:
            raise ValueError("Seeded group draw requires exactly four generated pots")
        result = [[] for _ in range(groups)]
        for pot, roster in enumerate(pots):
            for index, club in enumerate(roster):
                result[(index + pot) % groups].append(club)
        return result

    # Complete divisions are distributed in their existing sporting order.
    # Each division starts in a different group, preserving balance without
    # placing a complete cohort in one group.
    result = [[] for _ in range(groups)]
    offset = 0
    for _reg, roster in divisions:
        for club in roster:
            order = sorted(range(groups), key=lambda g: (len(result[g]), (g - offset) % groups))
            result[order[0]].append(club)
        offset = (offset + 1) % groups
    if any(len(group) != GROUP_SIZE for group in result):
        raise ValueError("Division-balanced draw could not fill every group")
    return result


def groups_payload(cup, owners, reg, edition, master, current, previous=None):
    """Encode a group roster and qualifier bracket for a staged knockout owner.

    The caller supplies a separately verified group base ID. Planning makes no
    table writes and does not reserve this ID.
    """
    if cup.get("format") != "groups_knockout" or not cup.get("divisions"):
        raise ValueError("Groups + Knockout requires selected divisions and a group stage")
    if any("entry_round" in division for division in cup["divisions"]):
        raise ValueError("Group-stage participants must enter together")
    cid, cohorts, clubs = cup_participants(cup, owners, reg, edition, current, previous)
    if type(master) is not int or not 1 <= master < 1024 or master == reg or master in owners:
        raise ValueError("Group master conflicts with an existing cup owner")
    config = cup.get("group_stage")
    plan = plan_groups(config, len(clubs))
    if cup.get("groups_plan") != plan:
        raise ValueError("Group stage does not match the planned field")
    groups = plan["group_count"]
    drawn = draw_group_clubs(cohorts, cup.get("draw") or {"method": "division_balanced"})
    roster = [club for group in drawn for club in group]
    return [1, cid, reg, edition, master, groups, GROUP_SIZE, config["legs"],
            config["qualifiers"], *roster, *knockout_round_words(plan["knockout"])]
