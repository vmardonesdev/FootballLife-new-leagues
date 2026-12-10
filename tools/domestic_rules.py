"""Offline round rules and deterministic opening draws for advanced cups."""

from hashlib import sha256

# Keep in step with the dormant runner's explicit rule bits.
RULE_EXPLICIT, RULE_REVERSE, RULE_NEUTRAL, RULE_EXTRA_TIME, RULE_PENALTIES = (1, 2, 4, 8, 16)
KNOCKOUT_DRAW_METHODS = ("fixed", "random")
GROUP_DRAW_METHODS = ("random", "seeded", "division_balanced")
REMOVED_DATE_OPTIONS = {
    "round_dates": "Manual round dates were removed from V1. Scheduling is automatic.",
    "group_dates": "Manual group dates were removed from V1. Scheduling is automatic.",
}


def validate_phase_options(request):
    fmt = request.get("format")
    if "round_rules" in request and fmt not in ("knockout", "groups_knockout"):
        raise ValueError("round rules require a knockout phase")
    if "draw" in request and fmt not in ("knockout", "groups_knockout"):
        raise ValueError("draw settings require a knockout or groups + knockout format")
    if "group_stage" in request and fmt != "groups_knockout":
        raise ValueError("group_stage requires groups + knockout")
    for option, message in REMOVED_DATE_OPTIONS.items():
        if option in request:
            raise ValueError(message)
    if "divisions" in request and isinstance(request["divisions"], list):
        for division in request["divisions"]:
            if isinstance(division, dict) and "top" in division:
                raise ValueError("Top N division selection was removed from V1. Select the complete division.")


def round_rules(spec, rounds, *, require_winner=True):
    if spec is None:
        spec = [{} for _ in range(rounds)]
    if not isinstance(spec, list) or len(spec) != rounds:
        raise ValueError("Supply one set of knockout rules per round")
    normalized = []
    for index, settings in enumerate(spec, 1):
        defaults = {"legs": 1, "venue": "home_away", "extra_time": True, "penalties": True}
        if not isinstance(settings, dict) or settings.keys() - {"legs", "extra_time", "penalties", "venue"}:
            raise ValueError("Invalid knockout round rules")
        rule = defaults | settings
        if rule["venue"] != "home_away":
            raise ValueError(f"Round {index}: home assignment is automatic in V1; remove custom venue order.")
        if (type(rule["legs"]) is not int or rule["legs"] not in (1, 2)
                or type(rule["extra_time"]) is not bool or type(rule["penalties"]) is not bool):
            raise ValueError("Invalid legs, extra time or penalties")
        if require_winner and not rule["penalties"]:
            raise ValueError(f"Round {index}: choose extra time and penalties or direct penalties. Penalties are required to resolve a level tie.")
        normalized.append(rule)
    return normalized


def rule_flags(rule):
    return (RULE_EXPLICIT | (RULE_REVERSE if rule["venue"] == "away_home" else 0)
            | (RULE_NEUTRAL if rule["venue"] == "neutral" else 0)
            | (RULE_EXTRA_TIME if rule["extra_time"] else 0) | (RULE_PENALTIES if rule["penalties"] else 0))


def round_dates(spec, rules):
    """One native day-of-year per leg. Null entries remain automatic."""
    if not isinstance(spec, list) or len(spec) != len(rules):
        raise ValueError("Supply one round_dates entry per knockout round")
    normalized = []
    for index, (days, rule) in enumerate(zip(spec, rules), 1):
        legs = rule["legs"]
        if days is None:
            normalized.append(None)
            continue
        if (not isinstance(days, list) or not 1 <= len(days) <= 2
                or any(d is not None and (type(d) is not int or not 0 <= d < 365) for d in days)):
            raise ValueError("Supply one native day or null per leg in round_dates")
        if any(day is not None for day in days[legs:]):
            raise ValueError(f"Round {index} has a saved return date with single-leg rules. "
                             "Use two legs to edit that date, or restore automatic dates.")
        # Rule changes alter the applicable slots, never the saved date overrides.
        normalized.append((days + [None] * legs)[:legs])
    return normalized


def group_date_settings(spec, matchdays):
    if (not isinstance(spec, list) or len(spec) != matchdays
            or any(d is not None and (type(d) is not int or not 0 <= d < 365) for d in spec)):
        raise ValueError("Supply one native day or null per group matchday in group_dates")
    return spec


def _draw_seed(value):
    if type(value) is not int or not 0 <= value <= 0xffffffff:
        raise ValueError("Draw seed must be an unsigned 32-bit integer")
    return value


def draw_settings(spec, *, format="knockout"):
    """Validate the deterministic V1 draw contract."""
    if format == "groups_knockout":
        if not isinstance(spec, dict):
            raise ValueError("Invalid group draw settings")
        method = spec.get("method")
        if method not in GROUP_DRAW_METHODS:
            raise ValueError("Group draw must be random, seeded or division_balanced")
        if spec.keys() - {"method", "seed"}:
            raise ValueError("Invalid group draw settings")
        if method == "random":
            return {"method": method, "seed": _draw_seed(spec.get("seed", 0))}
        if "seed" in spec:
            raise ValueError("A draw seed applies only to a random group draw")
        return {"method": method}
    if format != "knockout":
        raise ValueError("Draw settings require a knockout format")
    if not isinstance(spec, dict):
        raise ValueError("Invalid knockout draw settings")
    method = spec.get("method")
    if method not in KNOCKOUT_DRAW_METHODS:
        raise ValueError("Knockout draw must be fixed or random")
    if spec.keys() - {"method", "seed"}:
        raise ValueError("Invalid knockout draw settings")
    if method == "random":
        return {"method": method, "seed": _draw_seed(spec.get("seed", 0))}
    if "seed" in spec:
        raise ValueError("A draw seed applies only to a random knockout draw")
    return {"method": method}


def legacy_draw_settings(spec):
    """Compatibility parser retained only to identify removed pre-V1 contracts."""
    if not isinstance(spec, dict) or spec.keys() - {"method", "seed", "regions"}:
        raise ValueError("Invalid knockout draw settings")
    method, seed = spec.get("method"), spec.get("seed", 0)
    if method not in ("seeded", "shuffle", "regional") or type(seed) is not int:
        raise ValueError("Draw must be seeded, shuffle or regional with an integer seed")
    if method != "shuffle" and "seed" in spec:
        raise ValueError("A draw seed applies only to a shuffled draw")
    result = {"method": method, "seed": seed} if method == "shuffle" else {"method": method}
    if "regions" in spec:
        regions = spec["regions"]
        if method != "regional" or not isinstance(regions, dict) or not regions:
            raise ValueError("Club regions require a regional draw and a nonempty club ID map")
        normalized = {}
        for club, region in regions.items():
            key = str(club)
            if not (key.isascii() and key.isdigit() and len(key) <= 6 and 0 < int(key) < 1 << 18
                    and isinstance(region, str) and region.strip()) or str(int(key)) in normalized:
                raise ValueError("Club regions must have unique canonical club IDs and nonempty region names")
            normalized[str(int(key))] = region.strip()
        result["regions"] = normalized
    return result


def draw_clubs(clubs, entries, bracket, spec, regions=None):
    settings = draw_settings(spec)
    method = settings["method"]
    if method == "fixed":
        return clubs
    ordered = list(clubs)
    seed = settings["seed"]
    for stage in sorted(set(entries)):
        indexes = [i for i, entry in enumerate(entries) if entry == stage]
        shuffled = sorted((clubs[i] for i in indexes),
                          key=lambda c: (sha256(f"{seed}:{c}".encode()).digest(), c))
        for i, club in zip(indexes, shuffled):
            ordered[i] = club
    return ordered
