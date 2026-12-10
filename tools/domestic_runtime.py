"""Versioned Builder contract for the native Advanced domestic cup runner."""

from domestic_calendar import Capacity, Season, cup_calendar, runner_dates, schedule_cups
from domestic_knockout import cohort_payload
from domestic_rules import draw_settings, round_rules

RUNTIME_VERSION = 2
MAX_DIVISIONS = 8
DEFAULT_EUROPEAN_DAYS = (256, 287, 291, 314, 326, 340, 356)
DEFAULT_CALENDAR_DAYS = (65, 107, 149, 191, 233, 275, 317)


def selected_cohorts(cup, memberships):
    """Take the configured field from current competition-entry order.

    The native runner uses its own current league/table order for replacement edits.
    This first-edition contract is deterministic and preserves Best Placed Teams as
    the first N entries at Build time.
    """
    cohorts = []
    for division in cup["divisions"]:
        teams = memberships.get(division["cid"])
        if not isinstance(teams, (list, tuple)):
            raise ValueError("Missing current membership for division %d" % division["reg"])
        ordered, seen = [], set()
        for team in teams:
            if type(team) is not int or not 0 < team < (1 << 18):
                raise ValueError("Invalid participant in division %d" % division["reg"])
            if team not in seen:
                ordered.append(team)
                seen.add(team)
        if len(ordered) != division["clubs"]:
            raise ValueError("Division %d membership changed after planning" % division["reg"])
        cohorts.append((division["reg"], ordered))
    return cohorts


def _absolute_day(season, day):
    return season.offset(day)


def _native_day(season, absolute):
    start = season.year * 365
    if season.european and absolute >= (season.year + 1) * 365:
        start = (season.year + 1) * 365
    return absolute - start


def _runtime_model(cup, season, *, preferred=None):
    bracket = cup["knockout"]
    rules = round_rules(cup.get("round_rules"), len(bracket["rounds"]))
    timeline = list(preferred or (DEFAULT_EUROPEAN_DAYS if season.european else DEFAULT_CALENDAR_DAYS))
    if not timeline:
        raise ValueError("The cup has no automatic date template")
    while len(timeline) < len(rules):
        timeline.append(min(season.last % 365, timeline[-1] + 7))
    preferred_events = {}
    for index, rule in enumerate(rules):
        for leg in range(1, rule["legs"] + 1):
            preferred_events[(cup["code"], index, leg)] = _absolute_day(
                season, (timeline[index] + 3 * (leg - 1)) % 365)
    scheduling_cup = {k: v for k, v in cup.items() if k != "draw"}
    scheduling_cup["round_rules"] = rules
    model = cup_calendar(scheduling_cup, season, range(1, cup["participant_count"] + 1),
                         preferred=preferred_events)
    return model


def _model_dates(model, season, schedule):
    result = []
    previous_last = None
    for names, flags in model.rounds:
        first = schedule[names[0]]
        second = schedule[names[1]] if len(names) > 1 else 0
        if previous_last is None:
            fill = max(season.first, first - 56)
        else:
            fill = previous_last + 1
        result.append((_native_day(season, first), _native_day(season, second) if second else 0,
                       _native_day(season, fill), flags))
        previous_last = second or first
    return result


def runtime_dates(cup, season, *, preferred=None, commitments=(), capacity=None):
    """Return one (day, return day, fill day, flags) record per knockout round."""
    model = _runtime_model(cup, season, preferred=preferred)
    capacity = capacity or Capacity(
        256, max(1, model.matches), max(1, model.fixtures), max(1, model.dates),
        max(1, model.kinds), dates_per_vector=38)
    schedule = schedule_cups([model], commitments, capacity)
    return _model_dates(model, season, schedule)


def runtime_dates_many(cups, seasons, *, commitments=(), capacity=None):
    """Schedule independent cups together, respecting daily capacity and three-day rest."""
    models = [_runtime_model(cup, season) for cup, season in zip(cups, seasons)]
    capacity = capacity or Capacity(
        256, max(1, sum(model.matches for model in models)),
        max(1, sum(model.fixtures for model in models)),
        max(1, sum(model.dates for model in models)),
        max(1, max(model.kinds for model in models)), dates_per_vector=38)
    schedule = schedule_cups(models, commitments, capacity)
    return [_model_dates(model, season, schedule) for model, season in zip(models, seasons)]


def cup_packet(cup, cid, reg, cohorts, dates, *, regions=None, european=True):
    """Flatten one cup into the native `domestic_cup data=` word contract."""
    divisions = cup["divisions"]
    if not 1 <= len(divisions) <= MAX_DIVISIONS:
        raise ValueError("Advanced cup division count is outside the native contract")
    bracket = cup["knockout"]
    if len(dates) != len(bracket["rounds"]):
        raise ValueError("Advanced cup needs one runtime date record per round")
    draw = draw_settings(cup.get("draw") or {"method": "fixed"}, format=cup.get("format"))
    graph_cup = {key: value for key, value in cup.items() if key != "draw"}
    graph = cohort_payload(graph_cup, cid, reg, 2026, cohorts, regions=regions)
    words = [RUNTIME_VERSION, cid, reg, cup["display_region"], divisions[0]["reg"],
             int(bool(european)), len(bracket["rounds"]), len(divisions),
             0 if draw["method"] == "fixed" else 1, draw.get("seed", 0)]
    for division in divisions:
        words.extend((division["reg"], division["clubs"],
                      division.get("entry_round", 1)))
    for day, second, fill, rules in dates:
        if not (0 <= day < 365 and 0 <= second < 365 and 0 <= fill < 365
                and 0 <= rules < 32 and (not second or second > day)):
            raise ValueError("Invalid Advanced cup runtime date record")
        words.extend((day, second, fill, rules))
    words.extend(graph)
    if any(type(word) is not int or not 0 <= word <= 0xffffffff for word in words):
        raise ValueError("Advanced cup runtime word is outside uint32")
    return words


def world_line(words):
    if not words:
        raise ValueError("Advanced cup runtime contract is empty")
    return "domestic_cup data=" + ",".join(map(str, words))


def world_lines(cups, owners, memberships, *, european_by_region, commitments=(), capacity=None):
    """Build all per-cup contracts after table staging."""
    prepared = []
    for cup in cups:
        owner = owners.get(cup["reg"])
        if not owner or owner.get("cid") != cup["cid"] or owner.get("code") != cup["code"]:
            raise ValueError("%s has no matching staged owner" % cup["code"])
        cohorts = selected_cohorts(cup, memberships)
        european = bool(european_by_region.get(cup["display_region"], True))
        season = Season(2026, european)
        prepared.append((cup, cohorts, european, season))
    dates = runtime_dates_many([row[0] for row in prepared], [row[3] for row in prepared],
                               commitments=commitments, capacity=capacity)
    lines = []
    for (cup, cohorts, european, _season), cup_dates in zip(prepared, dates):
        regions = cup.get("draw", {}).get("regions")
        if regions is not None:
            regions = {int(club): region for club, region in regions.items()}
        lines.append(world_line(cup_packet(
            cup, cup["cid"], cup["reg"], cohorts, cup_dates,
            regions=regions, european=european)))
    return lines
