"""Planner tests, plus a shared Python/native fixture when run with --native."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from domestic_knockout import knockout_payload, plan_knockout
import leaguebuilder as B
import mkleague as M
from test_advanced_domestic_cups import competition, regulation

FIELDS = (2, 16, 22, 32, 46, 48)


def fixture(count, cid=56, reg=68):
    division = {"reg": 67, "cid": 55, "clubs": count}
    cup = {"code": "Fixture", "ownership": "customized-original", "cid": cid, "reg": reg,
           "format": "knockout", "knockout": plan_knockout(count), "divisions": [division]}
    owners = {reg: {"cid": cid, "code": "Fixture", "suppress_stock": True}}
    current = {67: {"edition": 2027, "cid": 55, "clubs": list(range(count, 0, -1))}}
    return cup, owners, current


class FlexibleKnockout(unittest.TestCase):
    def test_requested_shapes(self):
        expected = {2: (0, [1]), 16: (0, [8, 4, 2, 1]), 22: (10, [6, 8, 4, 2, 1]),
                    32: (0, [16, 8, 4, 2, 1]), 46: (18, [14, 16, 8, 4, 2, 1]),
                    48: (16, [16, 16, 8, 4, 2, 1])}
        for count, (byes, ties) in expected.items():
            with self.subTest(count=count):
                plan = plan_knockout(count)
                self.assertEqual(plan["rounds"][0]["byes"], byes)
                self.assertEqual([len(r["ties"]) for r in plan["rounds"]], ties)
                self.assertEqual(plan["matches"], count - 1)

    def test_all_supported_fields_consume_each_entrant_and_predecessor_once(self):
        for count in range(2, 49):
            with self.subTest(count=count):
                plan = plan_knockout(count)
                self.assertEqual(plan, plan_knockout(count))
                next_ref, entrants = count + 1, count
                consumed = set()
                for stage in plan["rounds"]:
                    self.assertEqual(stage["entrants"], entrants)
                    for pair in stage["ties"]:
                        self.assertEqual(len(set(pair)), 2)
                        self.assertTrue(all(1 <= ref < next_ref and ref not in consumed for ref in pair))
                        consumed.update(pair)
                    next_ref += len(stage["ties"])
                    entrants -= len(stage["ties"])
                self.assertEqual(entrants, 1)
                self.assertEqual(consumed, set(range(1, 2 * count - 1)))

    def test_planner_validates_format_and_field_capacity(self):
        regs = {67: regulation(55, 67, "Top", 22, league=True), 68: regulation(56, 68, "Cup", 32)}
        regions = {55: 18, 56: 18}
        comp = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP")
        definition = {"kind": "national", "code": "CHILE_D1_CUP", "original": {"cid": 56, "reg": 68}}
        for fields in ({"format": "groups", "divisions": [{"original": 67}]}, {"format": "knockout"}):
            with self.assertRaisesRegex(B.BuildError, "format must be knockout"):
                B.plan_advanced_domestic_cups({"advanced_domestic_cups": [dict(definition, **fields)]},
                                              comp, regs, regions)
        recipe = {"advanced_domestic_cups": [dict(definition, format="knockout", divisions=[{"original": 67}])]}
        cups = B.plan_advanced_domestic_cups(recipe, comp, regs, regions)
        with patch.object(B, "game_leagues", return_value=[(67, 55, "Top", list(range(1, 23)))]):
            B.plan_domestic_participants(cups, recipe, None, [], regs, regions)
        self.assertEqual(cups[0]["knockout"], plan_knockout(22))
        with patch.object(B, "game_leagues", return_value=[(67, 55, "Top", list(range(1, 65)))]):
            with self.assertRaisesRegex(B.BuildError, "2–48"):
                B.plan_domestic_participants(cups, recipe, None, [], regs, regions)

    def test_payload_checks_owner_edition_and_cohorts(self):
        cup, owners, current = fixture(22)
        self.assertEqual(knockout_payload(cup, owners, 68, 2027, current)[:5], [1, 56, 68, 2027, 22])
        for count in (0, 1, 49, 64, True, 22.0):
            with self.assertRaisesRegex(ValueError, "2–48"):
                plan_knockout(count)
        for owner in ({}, {68: {"cid": 57, "code": "Fixture", "suppress_stock": True}}):
            with self.assertRaisesRegex(ValueError, "staged owner"):
                knockout_payload(cup, owner, 68, 2027, current)
        with self.assertRaisesRegex(ValueError, "edition"):
            knockout_payload(cup, owners, 68, 0, current)
        with self.assertRaisesRegex(ValueError, "current-edition"):
            knockout_payload(cup, owners, 68, 2028, current)
        current[67]["clubs"] = list(range(1, 22))
        with self.assertRaisesRegex(ValueError, "Incomplete membership"):
            knockout_payload(cup, owners, 68, 2027, current)
        current[67]["clubs"].append(1)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            knockout_payload(cup, owners, 68, 2027, current)

    def test_generated_cup_uses_reserved_owner_without_populating_tables(self):
        cup, _, current = fixture(22)
        del cup["cid"], cup["reg"]
        cup.update(ownership="advanced-generated", code="FL_ADV_FIXTURE", name="Fixture")
        comp = competition(55, "CHILE_D1_LEAGUE") + competition(112, "BELGIUM_CUP")
        regs = regulation(55, 67, "Top", 22, league=True) + regulation(112, 122, "Belgian Cup", 16)
        entries = bytearray()
        for club in current[67]["clubs"]:
            entry = bytearray(M.ENT)
            M.set_ent_cid(entry, 55)
            entry[:4] = club.to_bytes(4, "little")
            entries += entry
        with tempfile.TemporaryDirectory(prefix="knockout-tables-") as tmp:
            M.write_tables(tmp, comp, regs, entries)
            tables, ids, owners = B.stage_advanced_domestic_cups(
                {"advanced_domestic_cups": [cup]}, Path(tmp) / "common/etc/pesdb", legacy_regs=())
            pair = ids["advanced:FL_ADV_FIXTURE"]
            self.assertEqual(tables[2], entries)
            self.assertEqual(knockout_payload(cup, owners, pair["reg"], 2027, current)[:5],
                             [1, pair["cid"], pair["reg"], 2027, 22])


def run_native():
    root = Path(__file__).resolve().parent / "native"
    zig = os.environ.get("ZIG") or shutil.which("zig")
    if not zig:
        raise SystemExit("Zig is required for the native knockout fixture")
    lines = [str(len(FIELDS))]
    for i, count in enumerate(FIELDS):
        cup, owners, current = fixture(count, cid=56 + i, reg=68 + i)
        words = knockout_payload(cup, owners, 68 + i, 2027, current)
        lines.append(" ".join(map(str, [len(words), *words])))
    with tempfile.TemporaryDirectory(prefix="domestic-knockout-") as folder:
        exe = Path(folder) / "domestic_knockout.exe"
        subprocess.run([zig, "cc", "-O2", "-fno-sanitize=undefined",
                        str(root / "test_domestic_knockout.c"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], input="\n".join(lines) + "\n", text=True, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        run_native()
    else:
        unittest.main()
