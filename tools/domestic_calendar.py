"""Plan advanced cup dates against an immutable snapshot of world commitments."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from domestic_knockout import MAX_KINDS, MAX_ROUNDS, MAX_ROUND_TIES, TIES_PER_KIND
from domestic_rules import draw_clubs, group_date_settings, round_dates, round_rules, rule_flags

REST = 3


@dataclass(frozen=True)
class Season:
    year: int
    european: bool

    def __post_init__(self):
        if (type(self.year) is not int or type(self.european) is not bool
                or not 1990 <= self.year <= 2200 - self.european):
            raise ValueError("Season is outside the native date range")

    @property
    def first(self):
        return self.year * 365 + (181 if self.european else 0)

    @property
    def last(self):
        return self.first + 364

    def offset(self, day):
        """Convert a native day-of-year, using the game's non-leap calendar."""
        if type(day) is not int or not 0 <= day < 365:
            raise ValueError("Native days of year must be 0–364")
        return self.year * 365 + day + (365 if self.european and day < 181 else 0)


@dataclass(frozen=True)
class Capacity:
    """Daily slots and remaining global resource headroom from the target layout."""
    daily: int
    matches: int
    fixtures: int
    dates: int
    kinds_per_cup: int
    dates_per_vector: int | None = None

    @classmethod
    def from_layout(cls, calendar_size, match_id_bytes, *, matches, fixtures, dates, kinds_per_cup,
                    dates_per_vector=None):
        # fl26layout.h: 365 day records, each ending in a 0x94-byte event tail.
        if match_id_bytes not in (2, 4) or calendar_size % 365:
            raise ValueError("Invalid native daily calendar layout")
        id_bytes = calendar_size // 365 - 0x94
        if id_bytes <= 0 or id_bytes % match_id_bytes:
            raise ValueError("Invalid native daily calendar slots")
        return cls(id_bytes // match_id_bytes, matches, fixtures, dates, kinds_per_cup, dates_per_vector)


@dataclass(frozen=True)
class Commitment:
    label: str
    day: int
    clubs: frozenset
    matches: int


@dataclass(frozen=True)
class Event:
    name: str
    clubs: frozenset
    matches: int
    first: int
    last: int
    after: tuple = ()
    preferred: int | None = None
    manual: int | None = None


@dataclass(frozen=True)
class CupCalendar:
    events: tuple
    matches: int
    fixtures: int
    dates: int
    kinds: int
    max_club_matches: int
    rounds: tuple
    group_events: tuple = ()
    split_events: tuple = ()
    date_vectors: tuple = ()


def cup_calendar(cup, season, clubs, *, manual=None, windows=None, preferred=None, split_groups=False, regions=None):
    """Make scheduling events and resource estimates from a validated cup plan.

    Event names are (cup code, zero-based phase round/day, leg); group matchdays
    use leg 0 and knockout legs use 1 or 2. Dates are absolute game days. Pass
    club IDs in participant selection order, before applying the configured draw.
    """
    groups = cup.get("groups_plan")
    bracket = groups["knockout"] if groups else cup["knockout"]
    rules = round_rules(cup.get("round_rules"), len(bracket["rounds"]))
    manual, windows, preferred = dict(manual or {}), windows or {}, preferred or {}

    def manual_day(r, leg, native_day):
        if native_day is None:
            return
        name = (cup["code"], r, leg)
        day = season.offset(native_day)
        if name in manual and manual[name] != day:
            raise ValueError(f"{name}: conflicting manual dates")
        manual[name] = day

    if "round_dates" in cup:
        for r, days in enumerate(round_dates(cup["round_dates"], rules)):
            for leg, native_day in enumerate(days or [], 1):
                manual_day(r, leg, native_day)
    if "group_dates" in cup:
        if not groups:
            raise ValueError("Group dates require a group stage")
        for d, native_day in enumerate(group_date_settings(cup["group_dates"], groups["group_matchdays"])):
            manual_day(d, 0, native_day)
    clubs = tuple(clubs)
    if (len(clubs) != len(set(clubs)) or len(clubs) != cup["participant_count"]
            or any(type(c) is not int or c < 1 for c in clubs)):
        raise ValueError("Calendar needs every unique selected cup entrant")
    field = frozenset(clubs)
    events, round_names = [], []

    def add(index, leg, matches, possible):
        name = (cup["code"], index, leg)
        first, last = windows.get(name, (season.first, season.last))
        if not season.first <= first <= last <= season.last:
            raise ValueError(f"{name}: date window is outside the edition")
        after = (events[-1].name,) if events else ()
        events.append(Event(name, possible, matches, first, last, after, preferred.get(name), manual.get(name)))
        return name

    group_fixtures = group_dates = club_load = 0
    if groups:
        spec = cup["group_stage"]
        group_count = groups["group_count"]
        for day in range(groups["group_matchdays"]):
            add(day, 0, groups["group_peak_daily_matches"], field)
        # Provision a per-replica record for each matchday. The native group
        # registration and carrier sharing are still unverified.
        group_fixtures = group_dates = group_count * groups["group_matchdays"]
        club_load = 3 * spec["legs"]
        sources = [field] * (group_count * spec["qualifiers"])
    else:
        if "draw" in cup:
            entries = [d.get("entry_round", 1) for d in cup["divisions"] for _ in range(d.get("top", d["clubs"]))]
            clubs = draw_clubs(clubs, entries, bracket, cup["draw"], regions)
        sources = [frozenset({club}) for club in clubs]
    kinds = dates = 0
    if len(bracket["rounds"]) > MAX_ROUNDS:
        raise ValueError("Knockout exceeds the logical round inventory")
    for r, (stage, rule) in enumerate(zip(bracket["rounds"], rules)):
        ties = len(stage["ties"])
        if not 1 <= ties <= MAX_ROUND_TIES:
            raise ValueError("Knockout exceeds the per-round kind inventory")
        chunks = (ties + TIES_PER_KIND - 1) // TIES_PER_KIND
        kinds += chunks
        dates += chunks * rule["legs"]
        club_load += rule["legs"]
        winners = [sources[a - 1] | sources[b - 1] for a, b in stage["ties"]]
        possible = frozenset().union(*winners)
        sources.extend(winners)
        round_names.append(tuple(add(r, leg, ties, possible) for leg in range(1, rule["legs"] + 1)))
    if kinds > MAX_KINDS:
        raise ValueError("Knockout exceeds the available kind inventory")
    if (manual.keys() | windows.keys() | preferred.keys()) - {e.name for e in events}:
        raise ValueError("A calendar date refers to an unknown round or leg")
    group_events, split_events = (), ()
    if groups:
        group_count = groups["group_count"]
        group_days = groups["group_matchdays"]
        group_events = tuple(tuple(e.name for e in events[:group_days]) for _ in range(group_count))
        if split_groups:
            by_group = [frozenset(clubs[g::group_count]) for g in range(group_count)]
            alternate_names = tuple(tuple((*name, g) for name in names) for g, names in enumerate(group_events))
            split = []
            for g, names in enumerate(alternate_names):
                for i, name in enumerate(names):
                    event = events[i]
                    deps = (names[i - 1],) if i else ()
                    split.append(Event(name, by_group[g], len(by_group[g]) // 2, event.first, event.last,
                                       deps, event.preferred, event.manual))
            first_ko = events[group_days]
            split.append(Event(first_ko.name, first_ko.clubs, first_ko.matches, first_ko.first, first_ko.last,
                               tuple(names[-1] for names in alternate_names), first_ko.preferred, first_ko.manual))
            split.extend(events[group_days + 1:])
            split_events = tuple(split)
            group_events = alternate_names
    date_vectors = (dates,) + ((groups["group_matchdays"],) * groups["group_count"] if groups else ())
    return CupCalendar(tuple(events), sum(e.matches for e in events), group_fixtures + kinds,
                       group_dates + dates, kinds, club_load, tuple(zip(round_names, map(rule_flags, rules))),
                       group_events, split_events, date_vectors)


class NoCommonDate(ValueError):
    """The current event batches have no feasible schedule within their windows."""


def schedule_cups(cups, commitments, capacity, *, search_budget=50000):
    """Book joint cup dates without moving existing fixtures or relaxing rest.

    Prefer the requested round date. Explore alternatives inside each supplied
    window, and distinguish an exhausted search from a proved conflict.
    """
    if type(search_budget) is not int or search_budget <= 0:
        raise ValueError("Calendar search budget must be positive")
    cups, commitments = tuple(cups), tuple(commitments)
    for resource in ("matches", "fixtures", "dates"):
        required = sum(getattr(cup, resource) for cup in cups)
        if required > getattr(capacity, resource):
            raise ValueError(f"Calendar {resource} capacity: need {required}, have {getattr(capacity, resource)}")
    if any(cup.kinds > capacity.kinds_per_cup for cup in cups):
        raise ValueError("Calendar kind capacity is insufficient for a cup")
    if capacity.dates_per_vector is not None and any(
        records > capacity.dates_per_vector for cup in cups for records in cup.date_vectors
    ):
        raise ValueError("A cup exceeds native date-vector capacity")
    try:
        return _schedule_events((e for cup in cups for e in cup.events), commitments, capacity, search_budget)
    except NoCommonDate:
        if not any(cup.split_events for cup in cups):
            raise
        return _schedule_events((e for cup in cups for e in cup.split_events or cup.events),
                                commitments, capacity, search_budget)


def _schedule_events(items, commitments, capacity, search_budget):
    items = tuple(items)
    events = {event.name: event for event in items}
    if len(events) != len(items):
        raise ValueError("Duplicate cup calendar event")
    for event in items:
        if event.matches > capacity.daily:
            raise NoCommonDate(f"{event.name}: daily calendar headroom {capacity.daily} is below {event.matches}")

    used, busy = Counter(), defaultdict(set)
    for booked in commitments:
        used[booked.day] += booked.matches
        busy[booked.day].update(booked.clubs)
        if booked.matches < 0 or used[booked.day] > capacity.daily:
            raise ValueError(f"Existing daily calendar capacity exceeded on {booked.day} ({booked.label})")

    def conflict(event, day):
        if used[day] + event.matches > capacity.daily:
            return "daily calendar capacity"
        if any(event.clubs & busy.get(d, set()) for d in range(day - REST + 1, day + REST)):
            return "three-day rest"
        return None

    def reserve(event, day):
        used[day] += event.matches
        busy[day].update(event.clubs)
        chosen[event.name] = day

    chosen, todo, order = {}, set(events), []
    while todo:
        ready = [events[key] for key in todo if not (set(events[key].after) & todo)]
        if not ready or any(dep not in events for event in ready for dep in event.after):
            raise ValueError("Missing or cyclic calendar dependency")
        event = min(ready, key=lambda e: (e.last, e.last - e.first, e.name))
        order.append(event)
        todo.remove(event.name)

    latest = {e.name: e.last if e.manual is None else min(e.last, e.manual) for e in order}
    for event in reversed(order):
        for dep in event.after:
            latest[dep] = min(latest[dep], latest[event.name] - REST)
    for event in order:
        if event.first > latest[event.name] or (event.manual is not None and not event.first <= event.manual <= latest[event.name]):
            raise ValueError(f"{event.name}: dates cannot satisfy the window and preceding rounds or legs")
        if event.manual is not None:
            issue = conflict(event, event.manual)
            if issue:
                raise ValueError(f"{event.name}: manual date {event.manual} conflicts with {issue}")
            reserve(event, event.manual)

    exhausted = False
    failed = None

    def place(index):
        nonlocal search_budget, exhausted, failed
        if index == len(order):
            return True
        event = order[index]
        first = max([event.first, *(chosen[dep] + REST for dep in event.after)])
        if event.manual is not None:
            if first <= event.manual:
                return place(index + 1)
            failed = event.name
            return False
        target = event.preferred if event.preferred is not None else first
        for day in sorted(range(first, latest[event.name] + 1), key=lambda d: (abs(d - target), d)):
            if not search_budget:
                exhausted = True
                return False
            search_budget -= 1
            if conflict(event, day):
                continue
            reserve(event, day)
            if place(index + 1):
                return True
            used[day] -= event.matches
            busy[day].difference_update(event.clubs)
            del chosen[event.name]
            if exhausted:
                return False
        if failed is None:
            failed = event.name
        return False

    if not place(0):
        if exhausted:
            raise ValueError("Calendar search budget exhausted within the configured windows")
        raise NoCommonDate(f"{failed}: no date satisfies rest, dependency and daily calendar headroom")
    return {event.name: chosen[event.name] for event in order}


def runner_dates(cup, schedule):
    """Absolute first/second dates and rule bits for each native round plan."""
    return [(schedule[names[0]], schedule[names[1]] if len(names) == 2 else 0, rules)
            for names, rules in cup.rounds]


def group_dates(cup, schedule):
    """Absolute dates in the dormant group runner's group-major order."""
    return [schedule[name] if name in schedule else schedule[name[:3]] for days in cup.group_events for name in days]
