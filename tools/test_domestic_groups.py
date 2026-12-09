"""Groups + Knockout plans and the native handoff, using disposable fixtures."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from domestic_groups import groups_payload, plan_groups
import leaguebuilder as B
from test_advanced_domestic_cups import competition, regulation


def config(groups, size, legs=1, qualifiers=2):
    return {"groups": groups, "size": size, "legs": legs, "qualifiers": qualifiers}


def fixture(spec, cid=56, reg=68):
    count = spec["groups"] * spec["size"]
    lower = count // 2
    cup = {"format": "groups_knockout", "group_stage": spec, "groups_plan": plan_groups(spec, count),
           "cid": cid, "reg": reg, "code": "Fixture", "ownership": "customized-original",
           "divisions": [{"reg": 67, "cid": 55, "clubs": lower},
                         {"reg": 69, "cid": 57, "clubs": count - lower}]}
    owners = {reg: {"cid": cid, "code": "Fixture", "suppress_stock": True}}
    current = {67: {"cid": 55, "edition": 2027, "clubs": list(range(lower, 0, -1))},
               69: {"cid": 57, "edition": 2027, "clubs": list(range(lower + 1, count + 1))}}
    return cup, owners, current


class DomesticGroups(unittest.TestCase):
    def test_supported_edition_and_calendar_budgets(self):
        for groups, size, days, matches, knockout_dates in [(4, 4, 3, 24, 3), (6, 4, 3, 36, 4),
                                                          (8, 4, 3, 48, 4), (8, 6, 5, 120, 4),
                                                          (6, 8, 7, 168, 4), (4, 3, 3, 12, 3)]:
            for legs in (1, 2):
                with self.subTest(groups=groups, size=size, legs=legs):
                    plan = plan_groups(config(groups, size, legs), groups * size)
                    self.assertEqual(plan["group_matchdays"], days * legs)
                    self.assertEqual(plan["group_matches"], matches * legs)
                    self.assertEqual(plan["knockout_dates"], knockout_dates)
                    self.assertEqual(plan["total_matches"], matches * legs + groups * 2 - 1)
                    self.assertEqual((plan["group_base_regulations"], plan["group_replica_rows"]), (1, groups))

    def test_group_capacity_and_invalid_configuration(self):
        with self.assertRaisesRegex(ValueError, "64 clubs selected, 64 places configured.*limit is 48 clubs"):
            plan_groups(config(8, 8), 64)
        with self.assertRaisesRegex(ValueError, "49 clubs selected, 48 places configured.*limit is 48 clubs"):
            plan_groups(config(8, 6), 49)
        for size in (6, 8):  # 96 / 128 requires sixteen groups in these shapes
            with self.assertRaisesRegex(ValueError, "Invalid group count"):
                plan_groups(config(16, size), 16 * size)
        for invalid in (config(0, 4), config(4, 1), config(4, 4, 3), config(4, 4, True),
                        config(4, 4, qualifiers=5), config(1, 4, qualifiers=1)):
            with self.assertRaisesRegex(ValueError, "Invalid group count"):
                plan_groups(invalid, 16)
        with self.assertRaisesRegex(ValueError, "every selected club"):
            plan_groups(config(4, 4), 17)

    def test_payload_binds_staged_identity_and_cohorts(self):
        cup, owners, current = fixture(config(4, 4))
        words = groups_payload(cup, owners, 68, 2027, 370, current)
        self.assertEqual(words[:9], [1, 56, 68, 2027, 370, 4, 4, 1, 2])
        self.assertEqual(words[9:25], [club for start in range(1, 5) for club in range(start, 17, 4)])
        for master in (68, 510, 0, 1024):
            with self.assertRaisesRegex(ValueError, "Group master"):
                groups_payload(cup, owners | {510: {"cid": 301}}, 68, 2027, master, current)
        with self.assertRaisesRegex(ValueError, "current-edition"):
            groups_payload(cup, owners, 68, 2028, 370, current)
        with self.assertRaisesRegex(ValueError, "staged owner"):
            groups_payload(cup, {}, 68, 2027, 370, current)
        current[69]["clubs"][0] = 1
        with self.assertRaisesRegex(ValueError, "Duplicate participant"):
            groups_payload(cup, owners, 68, 2027, 370, current)

    def test_builder_keeps_identity_and_blocks_build(self):
        spec = config(4, 4, 2, 3)
        request = {"kind": "national", "code": "CHILE_D1_CUP", "original": {"cid": 56, "reg": 68},
                   "format": "groups_knockout", "group_stage": spec, "divisions": [{"original": 67}]}
        recipe = {"advanced_domestic_cups": [request]}
        regs = {67: regulation(55, 67, "Top", 16, league=True), 68: regulation(56, 68, "Cup", 32)}
        comps = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP")
        regions = {55: 18, 56: 18}
        cups = B.plan_advanced_domestic_cups(recipe, comps, regs, regions)
        with patch.object(B, "game_leagues", return_value=[(67, 55, "Top", list(range(1, 17)))]):
            B.plan_domestic_participants(cups, recipe, None, [], regs, regions)
            self.assertEqual(cups[0]["groups_plan"], plan_groups(spec, 16))
            request["divisions"][0]["entry_round"] = 2
            with self.assertRaisesRegex(B.BuildError, "entry_round requires the knockout format"):
                B.plan_domestic_participants(cups, recipe, None, [], regs, regions)
        self.assertEqual((cups[0]["cid"], cups[0]["reg"], cups[0]["code"]), (56, 68, "CHILE_D1_CUP"))
        with self.assertRaisesRegex(B.BuildError, "outside this stage"):
            B.require_advanced_domestic_cup_runtime(cups)

    def test_group_payload_preserves_top_n_and_season_membership(self):
        cup, owners, current = fixture(config(4, 4))
        cup["divisions"][0].update(clubs=10, top=8)
        current[67]["clubs"].extend([21, 22])
        previous = {67: {"edition": 2026, "cid": 55, "complete": True,
                         "clubs": [*range(1, 9), 23, 24], "standings": [23, 24, *range(8, 0, -1)]}}
        words = groups_payload(cup, owners, 68, 2027, 370, current, previous)
        self.assertEqual(words[9:13], [8, 4, 9, 13])
        self.assertEqual(set(words[9:25]), set(range(1, 17)))
        with self.assertRaisesRegex(ValueError, "previous-edition"):
            groups_payload(cup, owners, 68, 2027, 370, current)


def run_native():
    zig = os.environ.get("ZIG") or shutil.which("zig")
    if not zig:
        raise SystemExit("Zig is required for the native Groups + Knockout fixture")
    source = Path(__file__).resolve().parent / "native" / "test_domestic_groups.c"
    pairs = [(config(4, 4), config(6, 4, 2)), (config(8, 4), config(8, 6, 2)),
             (config(4, 3, 2, 1), config(6, 8, 2, 4))]
    with tempfile.TemporaryDirectory(prefix="domestic-groups-") as folder:
        exe = Path(folder) / "domestic_groups.exe"
        subprocess.run([zig, "cc", "-O2", "-fno-sanitize=undefined", str(source), "-o", str(exe)], check=True)
        for pair in pairs:
            lines = [" ".join(str(s["groups"] * s["size"]) for s in pair)]
            for spec, cid, reg, master in zip(pair, (56, 301), (68, 510), (370, 371)):
                cup, owners, current = fixture(spec, cid, reg)
                words = groups_payload(cup, owners, reg, 2027, master, current)
                lines.append(" ".join(map(str, [len(words), *words])))
            subprocess.run([str(exe)], input="\n".join(lines) + "\n", text=True, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        run_native()
    else:
        unittest.main()
