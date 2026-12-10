"""Offline match rules, draw, capacity and joint-calendar regressions."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from domestic_calendar import Capacity, Commitment, Season, cup_calendar, group_dates, runner_dates, schedule_cups
from domestic_groups import plan_groups
from domestic_knockout import plan_cohort_knockout, plan_knockout
from domestic_rules import draw_clubs, round_rules
import leaguebuilder as B


def cup(code, size, *, cohorts=None, spec=None, rules=None):
    plan = {"code": code, "participant_count": size, "round_rules": rules}
    if spec:
        plan.update(group_stage=spec, groups_plan=plan_groups(spec, size))
    else:
        plan["knockout"] = plan_cohort_knockout(cohorts) if cohorts else plan_knockout(size)
    return plan


CARABAO = [(24, 1)] * 3 + [(12, 2), (8, 3)]
CAPACITY = Capacity.from_layout(365 * (0x94 + 4 * 128), 4, matches=600, fixtures=140, dates=150, kinds_per_cup=14)


class MatchRulesAndCalendar(unittest.TestCase):
    def test_entrants_and_kind_date_record_budgets(self):
        season = Season(2026, True)
        for field, rounds, kinds in ((64, 6, 7), (92, 7, 10), (116, 7, 11), (128, 7, 11)):
            for legs in (1, 2):
                with self.subTest(field=field, legs=legs):
                    fixture = cup("Capacity", field, cohorts=CARABAO if field == 92 else None,
                                  rules=[{"legs": legs}] * rounds)
                    planned = cup_calendar(fixture, season, range(1, field + 1))
                    self.assertEqual((planned.matches, planned.kinds, planned.dates), ((field - 1) * legs, kinds, kinds * legs))
                    self.assertEqual(planned.max_club_matches, rounds * legs)
                    dates = runner_dates(planned, schedule_cups([planned], [], CAPACITY))
                    self.assertEqual(len(dates), rounds)
                    self.assertEqual(bool(dates[0][1]), legs == 2)
        fixture = cup("Capacity", 128, rules=[{"legs": 2}] * 7)
        planned = cup_calendar(fixture, season, range(1, 129))
        for resource, value in (("matches", 253), ("fixtures", 10), ("dates", 21), ("kinds_per_cup", 10)):
            limited = Capacity(**(vars(CAPACITY) | {resource: value}))
            with self.assertRaisesRegex(ValueError, "capacity"):
                schedule_cups([planned], [], limited)
        with self.assertRaisesRegex(ValueError, "date-vector capacity"):
            schedule_cups([planned], [], Capacity(**(vars(CAPACITY) | {"dates_per_vector": 21})))

    def test_groups_and_mixed_legs_keep_the_slice_9_envelope(self):
        for legs in (1, 2):
            spec = {"legs": legs, "qualifiers": 2}
            rules = [{}, {"legs": 2}, {"legs": 2}, {"extra_time": False}, {}]
            plan = cup_calendar(cup("Groups", 48, spec=spec, rules=rules), Season(2027, False), range(1, 49))
            self.assertEqual(plan.events[0].matches, 24)
            self.assertLessEqual(plan.matches, 600)
            actual = runner_dates(plan, schedule_cups([plan], [], CAPACITY))
            self.assertEqual(actual[-1][2], 1 | 8 | 16)
        with self.assertRaisesRegex(ValueError, "multiple of four"):
            cup("Groups", 63, spec={"legs": 1, "qualifiers": 2})

    def test_two_tie_break_methods_and_automatic_home_order(self):
        for legs in (1, 2):
            for extra_time in (True, False):
                with self.subTest(legs=legs, extra_time=extra_time):
                    rules = [{"legs": legs, "extra_time": extra_time}]
                    model = cup_calendar(cup("Final", 2, rules=rules), Season(2027, True), [1, 2])
                    dates = runner_dates(model, schedule_cups([model], [], CAPACITY))
                    self.assertEqual(bool(dates[0][1]), legs == 2)
                    self.assertEqual(dates[0][2], 1 | 16 | (8 if extra_time else 0))
                    rules[0]["penalties"] = False
                    with self.assertRaisesRegex(ValueError, "Penalties are required"):
                        cup_calendar(cup("Final", 2, rules=rules), Season(2027, True), [1, 2])
        for venue in ("neutral", "away_home"):
            with self.assertRaisesRegex(ValueError, "automatic"):
                round_rules([{"venue": venue}], 1)

    def test_fixed_random_and_staggered_draw_contracts(self):
        plan = plan_knockout(22)
        clubs = list(range(1, 23))
        entries = [1] * 22
        self.assertEqual(draw_clubs(clubs, entries, plan, {"method": "fixed"}), clubs)
        stages = [1] * 13 + [2] * 9
        bracket = plan_cohort_knockout([(13, 1), (9, 2)])
        settings = {"method": "random", "seed": 421}
        a = draw_clubs(clubs, stages, bracket, settings)
        self.assertEqual(a, draw_clubs(clubs, stages, bracket, settings))
        self.assertEqual(set(a[13:]), set(clubs[13:]))
        self.assertNotEqual(a, draw_clubs(clubs, stages, bracket, dict(settings, seed=422)))
        for removed in ({"method": "seeded"}, {"method": "regional", "regions": {}},
                        {"method": "shuffle", "seed": 1}):
            with self.assertRaisesRegex(ValueError, "fixed or random"):
                draw_clubs(clubs, entries, plan, removed)
        with self.assertRaisesRegex(ValueError, "Invalid legs"):
            round_rules([{"legs": 3}], 1)

    def test_manual_dates_capacity_and_joint_recovery(self):
        season = Season(2026, True)
        first, second = ("One", 0, 1), ("Two", 0, 1)
        booked = [Commitment("Continental", season.first + 3, frozenset({1}), 4)]
        one = cup_calendar(cup("One", 2), season, [1, 2], preferred={first: season.first + 5})
        two = cup_calendar(cup("Two", 2), season, [1, 3], manual={second: season.first + 9})
        result = schedule_cups([two, one], booked, CAPACITY)
        self.assertEqual(result[first], season.first + 6)
        self.assertEqual(result[second], season.first + 9)
        for day, reason in ((season.first + 4, "rest"), (season.last + 1, "window")):
            bad = cup_calendar(cup("One", 2), season, [1, 2], manual={first: day})
            with self.assertRaisesRegex(ValueError, reason):
                schedule_cups([bad], booked, CAPACITY)
        impossible = cup_calendar(cup("One", 2, rules=[{"legs": 2}]), season, [1, 2],
                                  manual={first: season.first + 8, ("One", 0, 2): season.first + 10})
        with self.assertRaisesRegex(ValueError, "preceding rounds or legs"):
            schedule_cups([impossible], [], CAPACITY)
        with self.assertRaisesRegex(ValueError, "headroom"):
            schedule_cups([one], [], Capacity(0, 12, 12, 12, 12))

    def test_european_and_calendar_year_boundaries(self):
        for season, occupied in ((Season(2026, True), [364, 1, 151]), (Season(2027, False), [1, 181, 363])):
            with self.subTest(season=season):
                calendar = cup_calendar(cup("Boundary", 4, rules=[{}, {"legs": 2}]), season, range(1, 5))
                commitments = [Commitment("Continental or international", season.offset(d), frozenset({1}), 2) for d in occupied]
                commitments.append(Commitment("Previous season", season.first - 1, frozenset({1}), 1))
                commitments.append(Commitment("Next season", season.last + 1, frozenset({1}), 1))
                dates = schedule_cups([calendar], commitments, CAPACITY)
                self.assertTrue(all(season.first <= d <= season.last for d in dates.values()))
                self.assertTrue(all(abs(d - m.day) >= 3 for d in dates.values() for m in commitments))
        self.assertEqual(Season(2026, True).offset(1) - Season(2026, True).offset(364), 2)

    def test_group_date_splitting_and_south_american_congestion(self):
        season = Season(2027, False)
        spec = {"legs": 2, "qualifiers": 2}
        fixture = cup("South", 16, spec=spec)
        league = B.cal_layout("Fixture", 16, 0, 0, False, True)
        booked = [Commitment("Split league", season.offset(d), frozenset({1}), 2)
                  for days in league.values() for d in days]
        booked += [Commitment("Continental", season.offset(d), frozenset({1}), 2) for d in B.CAL_LIBERTADORES]
        booked += [Commitment("International", season.offset(d), frozenset({1}), 0) for d in B.CAL_WINDOWS]
        limit = Capacity(7, 200, 100, 100, 14)
        common = cup_calendar(fixture, season, range(1, 17))
        with self.assertRaisesRegex(ValueError, "headroom"):
            schedule_cups([common], booked, limit)
        split = cup_calendar(fixture, season, range(1, 17), split_groups=True)
        dates = schedule_cups([split], booked, limit)
        groups = group_dates(split, dates)
        self.assertGreater(len(set(groups)), 6)
        self.assertGreaterEqual(runner_dates(split, dates)[0][0], max(groups) + 3)
        for day in groups[:6]:  # the group containing the club booked above
            self.assertTrue(all(abs(day - match.day) >= 3 for match in booked))

    def test_removed_recipe_dates_are_not_reinterpreted(self):
        season = Season(2026, True)
        fixture = cup("TwoLegs", 2, rules=[{"legs": 2}])
        fixture["round_dates"] = [[363, 2]]
        from domestic_rules import validate_phase_options
        with self.assertRaisesRegex(ValueError, "Manual round dates"):
            validate_phase_options({"format": "knockout", "round_dates": fixture["round_dates"]})

    def test_joint_european_cups_share_commitment_snapshot(self):
        season = Season(2026, True)
        league = next(dates for reg in B.DATE_SHIFT if (dates := B.league_days(reg, 38)))
        booked = [Commitment("Projected league rounds", season.offset(day), frozenset({1, 2}), 10)
                  for day in league]
        booked += [Commitment("International or continental", season.offset(day), frozenset({1}), 8)
                   for day in (239, 251, 267, 289, 314, 338, 21, 49, 70, 99)]
        north = cup_calendar(cup("National", 16, rules=[{}, {}, {"legs": 2}, {}]), season, range(1, 17))
        league = cup_calendar(cup("LeagueCup", 8), season, [1, *range(100, 107)])
        dates = schedule_cups([north, league], booked, CAPACITY)
        self.assertTrue(all(abs(a - b) >= 3 for a in dates.values() for b in (m.day for m in booked)))
        chosen = sorted(dates.values())
        self.assertTrue(all(b - a >= 3 for a, b in zip(chosen, chosen[1:])))

    def test_england_league_two_deep_run(self):
        season = Season(2026, True)
        start, league_clubs = season.first, frozenset(range(1, 25))
        rounds = [38 + 7 * i for i in range(39)] + [42 + 7 * i for i in (4, 8, 12, 16, 20, 24, 28)]
        booked = [Commitment("League Two", start + d, league_clubs, 12) for d in rounds]
        for label, indexes in (("FA Cup", (10, 14, 19, 23, 27, 31, 34, 36)),
                               ("EFL Trophy", (2, 5, 7, 11, 17, 21, 26, 29))):
            booked.extend(Commitment(label, start + 42 + 7 * i, frozenset({1}), 1) for i in indexes)
        booked.extend(Commitment("Promotion playoff", start + d, frozenset({1}), 1) for d in (309, 313, 320))
        # A continental draw on the same world date need not block a League Two club.
        booked.append(Commitment("Continental fixtures", start + 42, frozenset({500}), 6))
        rules = [{}] * 5 + [{"legs": 2}, {}]
        carabao = cup("Carabao", 92, cohorts=CARABAO, rules=rules)
        preferred = {("Carabao", r, leg): start + d for (r, leg), d in zip(
            [(0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (5, 2), (6, 1)],
            [42, 63, 105, 147, 196, 238, 259, 280])}
        narrow = {name: (d - 8, d + 8) for name, d in preferred.items()}
        blocked = cup_calendar(carabao, season, range(1, 93), preferred=preferred, windows=narrow)
        with self.assertRaisesRegex(ValueError, "Carabao.*5, 1"):
            schedule_cups([blocked], booked, CAPACITY)
        window = {name: (d - 15, d + 15) for name, d in preferred.items()}
        calendar = cup_calendar(carabao, season, range(1, 93), preferred=preferred, windows=window)
        dates = schedule_cups([calendar], booked, CAPACITY)
        load = sorted([x.day for x in booked if 1 in x.clubs] + list(dates.values()))
        self.assertEqual(len(rounds), 46)
        self.assertEqual(len(load), 73)
        self.assertEqual(min(b - a for a, b in zip(load, load[1:])), 3)
        self.assertEqual((calendar.matches, calendar.kinds, calendar.dates), (93, 10, 11))
        self.assertEqual([d - start for d in dates.values()], [42, 63, 105, 147, 196, 251, 265, 286])
        with self.assertRaisesRegex(ValueError, "headroom"):
            schedule_cups([calendar], booked, Capacity(35, 600, 140, 150, 14))


def run_native():
    direct = os.environ.get("CC")
    zig = os.environ.get("ZIG") or (None if direct else shutil.which("zig"))
    if not direct and not zig:
        raise SystemExit("CC or Zig is required for the native match-rule fixture")
    compiler = [direct] if direct else [zig, "cc"]
    season = Season(2027, False)
    dates = [(season.offset(95), season.offset(102), 1 | 2 | 16),
             (season.offset(109), 0, 1 | 4 | 8 | 16)]
    source = Path(__file__).resolve().parent / "native" / "test_domestic_rules.c"
    with tempfile.TemporaryDirectory(prefix="domestic-rules-") as folder:
        exe = Path(folder) / "domestic_rules.exe"
        subprocess.run([*compiler, "-O2", "-fno-sanitize=undefined", str(source), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], input="\n".join(" ".join(map(str, row)) for row in dates) + "\n",
                       text=True, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        run_native()
    else:
        unittest.main()
