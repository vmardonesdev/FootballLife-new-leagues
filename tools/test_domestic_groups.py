"""Frozen V1 Groups + Knockout planning contracts."""

import unittest
from unittest.mock import patch

from domestic_groups import GROUP_SIZE, MAX_GROUP_ENTRANTS, draw_group_clubs, groups_payload, plan_groups
import leaguebuilder as B
from test_advanced_domestic_cups import competition, regulation


def config(legs=1, qualifiers=2):
    return {"legs": legs, "qualifiers": qualifiers}


def fixture(spec, count=16, cid=56, reg=68):
    lower = count // 2
    cup = {
        "format": "groups_knockout", "group_stage": spec,
        "groups_plan": plan_groups(spec, count), "cid": cid, "reg": reg,
        "code": "Fixture", "ownership": "customized-original",
        "draw": {"method": "division_balanced"},
        "divisions": [{"reg": 67, "cid": 55, "clubs": lower},
                      {"reg": 69, "cid": 57, "clubs": count - lower}],
    }
    owners = {reg: {"cid": cid, "code": "Fixture", "suppress_stock": True}}
    current = {
        67: {"cid": 55, "edition": 2027, "clubs": list(range(1, lower + 1))},
        69: {"cid": 57, "edition": 2027, "clubs": list(range(lower + 1, count + 1))},
    }
    return cup, owners, current


class DomesticGroups(unittest.TestCase):
    def test_v1_derives_four_club_groups_and_budgets(self):
        for count, matchdays, matches, knockout_dates in (
                (8, 3, 12, 2), (16, 3, 24, 3), (24, 3, 36, 4),
                (32, 3, 48, 4), (64, 3, 96, 5)):
            for legs in (1, 2):
                with self.subTest(count=count, legs=legs):
                    plan = plan_groups(config(legs), count)
                    self.assertEqual(plan["group_count"], count // GROUP_SIZE)
                    self.assertEqual(plan["group_matchdays"], matchdays * legs)
                    self.assertEqual(plan["group_matches"], matches * legs)
                    self.assertEqual(plan["knockout_dates"], knockout_dates)
                    self.assertEqual(plan["group_base_regulations"], 1)
                    self.assertEqual(plan["group_replica_rows"], count // GROUP_SIZE)

    def test_rejects_removed_and_invalid_group_configuration(self):
        for removed in ({"groups": 4, "size": 4, "legs": 1, "qualifiers": 2},
                        {"groups": 4, "legs": 1, "qualifiers": 2},
                        {"legs": 1, "qualifiers": 2, "tiebreak": "head_to_head"}):
            with self.assertRaises(ValueError):
                plan_groups(removed, 16)
        for count in (6, 15, 17, 65, 68):
            with self.assertRaisesRegex(ValueError, "multiple of four"):
                plan_groups(config(), count)
        for spec in (config(3), config(0), config(1, 0), config(1, 3)):
            with self.assertRaisesRegex(ValueError, "Invalid"):
                plan_groups(spec, 16)
        with self.assertRaisesRegex(ValueError, "At least two|Invalid"):
            plan_groups(config(1, 1), 4)
        self.assertEqual(MAX_GROUP_ENTRANTS, 64)

    def test_all_draw_methods_are_deterministic_and_valid(self):
        divisions = [(67, list(range(1, 9))), (69, list(range(9, 17)))]
        for spec in ({"method": "random", "seed": 42},
                     {"method": "seeded"},
                     {"method": "division_balanced"}):
            with self.subTest(method=spec["method"]):
                first = draw_group_clubs(divisions, spec)
                again = draw_group_clubs(divisions, spec)
                self.assertEqual(first, again)
                self.assertEqual([len(group) for group in first], [4, 4, 4, 4])
                self.assertEqual({club for group in first for club in group}, set(range(1, 17)))
        random_a = draw_group_clubs(divisions, {"method": "random", "seed": 1})
        random_b = draw_group_clubs(divisions, {"method": "random", "seed": 2})
        self.assertNotEqual(random_a, random_b)
        seeded = draw_group_clubs(divisions, {"method": "seeded"})
        self.assertEqual([group[0] for group in seeded], [1, 2, 3, 4])
        with self.assertRaisesRegex(ValueError, "random, seeded or division_balanced"):
            draw_group_clubs(divisions, {"method": "regional"})

    def test_payload_uses_complete_divisions_and_draw(self):
        cup, owners, current = fixture(config())
        words = groups_payload(cup, owners, 68, 2027, 370, current)
        self.assertEqual(words[:10], [1, 56, 68, 2027, 370, 4, 4, 1, 2, 1])
        self.assertEqual(set(words[9:25]), set(range(1, 17)))
        cup["draw"] = {"method": "random", "seed": 17}
        random_words = groups_payload(cup, owners, 68, 2027, 370, current)
        self.assertEqual(random_words, groups_payload(cup, owners, 68, 2027, 370, current))
        self.assertNotEqual(words[9:25], random_words[9:25])
        for master in (68, 510, 0, 1024):
            with self.assertRaisesRegex(ValueError, "Group master"):
                groups_payload(cup, owners | {510: {"cid": 301}}, 68, 2027, master, current)
        with self.assertRaisesRegex(ValueError, "current-edition"):
            groups_payload(cup, owners, 68, 2028, 370, current)
        with self.assertRaisesRegex(ValueError, "staged owner"):
            groups_payload(cup, {}, 68, 2027, 370, current)

    def test_builder_applies_scope_and_remains_stage2_runtime(self):
        spec = config(2, 2)
        request = {"kind": "national", "code": "CHILE_D1_CUP",
                   "original": {"cid": 56, "reg": 68}, "format": "groups_knockout",
                   "group_stage": spec, "draw": {"method": "seeded"},
                   "divisions": [{"original": 67}]}
        recipe = {"advanced_domestic_cups": [request]}
        regs = {67: regulation(55, 67, "Top", 16, league=True),
                68: regulation(56, 68, "Cup", 32)}
        comps = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP")
        regions = {55: 18, 56: 18}
        cups = B.plan_advanced_domestic_cups(recipe, comps, regs, regions)
        with patch.object(B, "game_leagues",
                          return_value=[(67, 55, "Top", list(range(1, 17)))]):
            B.plan_domestic_participants(cups, recipe, None, [], regs, regions)
            self.assertEqual(cups[0]["groups_plan"], plan_groups(spec, 16))
            self.assertEqual(cups[0]["draw"], {"method": "seeded"})
            request["divisions"][0]["entry_round"] = 2
            with self.assertRaisesRegex(B.BuildError, "entry_round requires the knockout format"):
                B.plan_domestic_participants(cups, recipe, None, [], regs, regions)
        self.assertEqual((cups[0]["cid"], cups[0]["reg"], cups[0]["code"]),
                         (56, 68, "CHILE_D1_CUP"))
        with self.assertRaisesRegex(B.BuildError, "outside this stage"):
            B.require_advanced_domestic_cup_runtime(cups)

    def test_builder_rejects_top_and_removed_options(self):
        request = {"kind": "national", "code": "CHILE_D1_CUP",
                   "original": {"cid": 56, "reg": 68}, "format": "groups_knockout",
                   "group_stage": config(), "divisions": [{"original": 67, "top": 8}]}
        recipe = {"advanced_domestic_cups": [request]}
        regs = {67: regulation(55, 67, "Top", 16, league=True),
                68: regulation(56, 68, "Cup", 32)}
        comps = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP")
        with self.assertRaisesRegex(B.BuildError, "Top N"):
            B.plan_advanced_domestic_cups(recipe, comps, regs, {55: 18, 56: 18})
        request["divisions"] = [{"original": 67}]
        request["group_dates"] = [None] * 6
        with self.assertRaisesRegex(B.BuildError, "Manual group dates"):
            B.plan_advanced_domestic_cups(recipe, comps, regs, {55: 18, 56: 18})


if __name__ == "__main__":
    unittest.main()
