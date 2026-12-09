"""Offline contracts for the configurable Advanced knockout runtime."""

import unittest

from domestic_calendar import Season
from domestic_knockout import cohort_payload, plan_cohort_knockout, plan_knockout
from domestic_runtime import (RUNTIME_VERSION, cup_packet, runtime_dates,
                              runtime_dates_many, selected_cohorts, world_line, world_lines)


def make_cup(code, sizes, *, entries=None, legs=1, display_region=29):
    entries = entries or [1] * len(sizes)
    bracket = plan_cohort_knockout(list(zip(sizes, entries)))
    rule = {"legs": legs}
    return {
        "code": code,
        "cid": 200,
        "reg": 200,
        "display_region": display_region,
        "european": True,
        "format": "knockout",
        "kind": "league",
        "participant_count": sum(sizes),
        "divisions": [
            {"reg": 10 + i, "cid": 100 + i, "clubs": size,
             "entry_round": entry}
            for i, (size, entry) in enumerate(zip(sizes, entries))
        ],
        "knockout": bracket,
        "round_rules": [dict(rule) for _ in bracket["rounds"]],
    }


class KnockoutShapes(unittest.TestCase):
    def test_eight_team_standard(self):
        graph = plan_knockout(8)
        self.assertEqual([len(round_["ties"]) for round_ in graph["rounds"]], [4, 2, 1])
        self.assertEqual(graph["matches"], 7)

    def test_six_team_byes(self):
        graph = plan_knockout(6)
        self.assertEqual(graph["rounds"][0]["entrants"], 6)
        self.assertEqual(graph["rounds"][0]["byes"], 2)
        self.assertEqual([len(round_["ties"]) for round_ in graph["rounds"]], [2, 2, 1])

    def test_irregular_count_preliminary(self):
        graph = plan_knockout(13)
        self.assertEqual(graph["rounds"][0]["entrants"], 13)
        self.assertEqual(graph["rounds"][0]["byes"], 3)
        self.assertEqual(graph["matches"], 12)

    def test_staggered_entries(self):
        graph = plan_cohort_knockout([(8, 1), (4, 2)])
        self.assertGreater(len(graph["rounds"][0]["ties"]), 0)
        self.assertEqual(graph["rounds"][1]["incoming"], 4)
        self.assertEqual(graph["matches"], 11)

    def test_two_legged_dates_and_contract(self):
        cup = make_cup("FL_ADV_TWO", [8], legs=2)
        dates = runtime_dates(cup, Season(2026, True))
        self.assertEqual(len(dates), 3)
        self.assertTrue(all(second > day for day, second, _fill, _flags in dates))
        cohorts = [(division["reg"], list(range(1, 9)))
                   for division in cup["divisions"]]
        words = cup_packet(cup, 200, 200, cohorts, dates)
        self.assertEqual(words[0], RUNTIME_VERSION)
        self.assertEqual(words[3], 29)
        self.assertEqual(words[6], 3)
        self.assertEqual(len(words) > 40, True)

    def test_selected_staggered_divisions_cross_cup_isolation(self):
        first = make_cup("FL_ADV_A", [8, 4], entries=[1, 2])
        second = make_cup("FL_ADV_B", [8], display_region=17)
        first["divisions"][1]["reg"] = 12
        first["divisions"][1]["cid"] = 102
        memberships = {100: list(range(1000, 1008)), 102: list(range(2000, 2004))}
        cohorts = selected_cohorts(first, memberships)
        self.assertEqual([len(cohort) for _, cohort in cohorts], [8, 4])
        graph = cohort_payload(first, 200, 200, 2026, cohorts)
        self.assertGreater(len(graph), 20)
        self.assertNotEqual(first["code"], second["code"])

    def test_builder_world_lines_keep_identity_and_presentation_region(self):
        cup = make_cup("FL_ADV_MULTI", [8])
        memberships = {100: list(range(500, 508))}
        owners = {200: {"cid": 200, "code": "FL_ADV_MULTI", "suppress_stock": False}}
        lines = world_lines([cup], owners, memberships,
                            european_by_region={29: True})
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("domestic_cup data="))
        values = [int(value) for value in lines[0].split("=", 1)[1].split(",")]
        self.assertEqual((values[1], values[2], values[3]), (200, 200, 29))

    def test_simultaneous_cups_are_scheduled_jointly(self):
        first = make_cup("FL_ADV_SHARED_A", [8])
        second = make_cup("FL_ADV_SHARED_B", [8])
        dates = runtime_dates_many([first, second], [Season(2026, True), Season(2026, True)])
        by_day = {}
        for cup_dates in dates:
            for day, _second, _fill, _rules in cup_dates:
                by_day.setdefault(day, []).append(cup_dates)
        self.assertTrue(any(len(rows) == 1 for rows in by_day.values()))
        self.assertNotEqual(dates[0][0][0], dates[1][0][0])

    def test_fixed_edition_graph_can_be_reidentified_without_changing_identity(self):
        cup = make_cup("FL_ADV_EDITION", [8])
        cohorts = [(10, list(range(1, 9)))]
        first = cohort_payload(cup, 200, 200, 2026, cohorts)
        next_edition = cohort_payload(cup, 200, 200, 2027, cohorts)
        self.assertEqual(first[:3], next_edition[:3])
        self.assertEqual(first[3], 2026)
        self.assertEqual(next_edition[3], 2027)
        self.assertEqual(first[4:], next_edition[4:])

    def test_runtime_packet_preserves_random_draw_for_annual_native_redraw(self):
        cup = make_cup("FL_ADV_RANDOM", [8])
        cup["draw"] = {"method": "random", "seed": 91}
        cohorts = [(10, list(range(1, 9)))]
        dates = runtime_dates(cup, Season(2026, True))
        words = cup_packet(cup, 200, 200, cohorts, dates)
        self.assertEqual(words[0], RUNTIME_VERSION)
        self.assertEqual(words[8:10], [1, 91])
        self.assertEqual(words[10], 10)  # first division starts after draw header

    def test_runtime_packet_rejects_removed_draw_and_incomplete_division(self):
        cup = make_cup("FL_ADV_LEGACY", [8])
        cohorts = [(10, list(range(1, 9)))]
        dates = runtime_dates(cup, Season(2026, True))
        cup["draw"] = {"method": "regional", "regions": {}}
        with self.assertRaisesRegex(ValueError, "fixed or random"):
            cup_packet(cup, 200, 200, cohorts, dates)
        cup["draw"] = {"method": "fixed"}
        with self.assertRaisesRegex(ValueError, "membership changed"):
            selected_cohorts(cup, {100: list(range(1, 8))})

    def test_world_line_rejects_empty_contract(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            world_line([])


if __name__ == "__main__":
    unittest.main()
