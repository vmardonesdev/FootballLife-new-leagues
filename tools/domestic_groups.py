"""Offline group-stage planning for advanced domestic cups."""

from domestic_knockout import TIES_PER_KIND, cup_participants, knockout_round_words, plan_knockout

MAX_GROUPS = 8
MAX_GROUP_SIZE = 8
MAX_GROUP_ENTRANTS = 48  # current ccup group-master field, separate from knockout capacity


def plan_groups(config, count):
    if not isinstance(config, dict) or set(config) != {"groups", "size", "legs", "qualifiers"}:
        raise ValueError("Group stage requires groups, size, legs and qualifiers")
    groups, size, legs, qualifiers = (config[key] for key in ("groups", "size", "legs", "qualifiers"))
    if (any(type(value) is not int for value in (groups, size, legs, qualifiers))
            or not 1 <= groups <= MAX_GROUPS or not 2 <= size <= MAX_GROUP_SIZE
            or legs not in (1, 2) or not 1 <= qualifiers <= size or groups * qualifiers < 2):
        raise ValueError("Invalid group count, group size, legs or qualifiers")
    places = groups * size
    field = f"{count} clubs selected, {places} places configured ({groups} groups of {size})"
    if max(places, count) > MAX_GROUP_ENTRANTS:
        raise ValueError(f"{field}. The current group-stage limit is {MAX_GROUP_ENTRANTS} clubs. "
                         "Reduce the field and group capacity or choose Knockout.")
    if places != count:
        raise ValueError(f"{field}. Adjust the group count or size to place every selected club.")
    knockout = plan_knockout(groups * qualifiers)
    group_matches = groups * size * (size - 1) // 2 * legs
    return {"group_matchdays": (size - 1 + size % 2) * legs,
            "group_matches": group_matches, "group_peak_daily_matches": groups * (size // 2),
            "knockout_dates": len(knockout["rounds"]),
            "knockout_kinds": sum((len(r["ties"]) + TIES_PER_KIND - 1) // TIES_PER_KIND
                                  for r in knockout["rounds"]),
            "total_matches": group_matches + knockout["matches"],
            "group_base_regulations": 1, "group_replica_rows": groups, "knockout": knockout}


def groups_payload(cup, owners, reg, edition, master, current, previous=None):
    """Encode a group roster and qualifier bracket for a staged knockout owner.

    The caller supplies a separately verified group base ID. Planning makes no
    table writes and does not reserve this ID.
    """
    if cup.get("format") != "groups_knockout" or not cup.get("divisions"):
        raise ValueError("Groups + Knockout requires selected divisions and a group stage")
    if any("entry_round" in division for division in cup["divisions"]):
        raise ValueError("Group-stage participants must enter together")
    cid, _, clubs = cup_participants(cup, owners, reg, edition, current, previous)
    if type(master) is not int or not 1 <= master < 1024 or master == reg or master in owners:
        raise ValueError("Group master conflicts with an existing cup owner")
    config = cup.get("group_stage")
    plan = plan_groups(config, len(clubs))
    if cup.get("groups_plan") != plan:
        raise ValueError("Group stage does not match the planned field")
    groups, size, legs, qualifiers = (config[key] for key in ("groups", "size", "legs", "qualifiers"))
    roster = [club for group in range(groups) for club in clubs[group::groups]]
    return [1, cid, reg, edition, master, groups, size, legs, qualifiers, *roster,
            *knockout_round_words(plan["knockout"])]
