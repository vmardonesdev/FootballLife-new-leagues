"""Offline participant resolution for advanced domestic cups."""


def club_ids(clubs, reg):
    if (not isinstance(clubs, (tuple, list)) or not clubs
            or any(type(club) is not int or club <= 0 for club in clubs)):
        raise ValueError("Invalid membership for division %d" % reg)
    if len(set(clubs)) != len(clubs):
        raise ValueError("Duplicate participant in division %d" % reg)
    return set(clubs)


def validate_memberships(divisions, memberships):
    seen = set()
    for division in divisions:
        reg = division["reg"]
        clubs = club_ids(memberships.get(reg), reg)
        if len(clubs) != division["clubs"]:
            raise ValueError("Incomplete membership for division %d" % reg)
        if clubs & seen:
            raise ValueError("Duplicate participant across divisions")
        seen.update(clubs)


def select_participants(divisions, edition, current, previous=None):
    """Resolve one edition from fresh full rosters and completed previous standings.

    Editions are consecutive integer sporting-season labels in the same calendar.
    Input club IDs are canonical database IDs, not native club handles.
    """
    if type(edition) is not int or edition < 1:
        raise ValueError("Invalid cup edition")
    memberships = {}
    for division in divisions:
        reg = division["reg"]
        row = current.get(reg, {})
        if row.get("edition") != edition or row.get("cid") != division["cid"]:
            raise ValueError("Missing current-edition membership for division %d" % reg)
        memberships[reg] = row.get("clubs")
    validate_memberships(divisions, memberships)
    cohorts = []
    for division in divisions:
        reg = division["reg"]
        clubs = set(memberships[reg])
        top = division.get("top")
        if top is None:
            selected = sorted(clubs)
        else:
            if type(top) is not int or not 1 <= top <= len(clubs):
                raise ValueError("Invalid Top N limit for division %d" % reg)
            row = (previous or {}).get(reg, {})
            if (row.get("edition") != edition - 1 or row.get("cid") != division["cid"]
                    or row.get("complete") is not True):
                raise ValueError("Top N requires completed previous-edition results for division %d" % reg)
            standings = row.get("standings")
            old_clubs = club_ids(row.get("clubs"), reg)
            if len(old_clubs) != division["clubs"] or club_ids(standings, reg) != old_clubs:
                raise ValueError("Incomplete final standings for division %d" % reg)
            selected = [club for club in standings if club in clubs][:top]
            if len(selected) != top:
                raise ValueError("Not enough ranked clubs still in division %d" % reg)
        cohorts.append((reg, selected))
    return cohorts
