"""Knockout planner tests and native graph and runner fixtures (--native)."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from domestic_knockout import knockout_payload, plan_cohort_knockout, plan_knockout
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
        for count in range(2, 129):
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
        with patch.object(B, "game_leagues", return_value=[(67, 55, "Top", list(range(1, 130)))]):
            with self.assertRaisesRegex(B.BuildError, "2–128"):
                B.plan_domestic_participants(cups, recipe, None, [], regs, regions)

    def test_payload_checks_owner_edition_and_cohorts(self):
        cup, owners, current = fixture(22)
        self.assertEqual(knockout_payload(cup, owners, 68, 2027, current)[:5], [1, 56, 68, 2027, 22])
        for count in (0, 1, 129, True, 22.0):
            with self.assertRaisesRegex(ValueError, "2–128"):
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


class StaggeredKnockout(unittest.TestCase):
    def test_delayed_entry_and_byes(self):
        cases = [([(13, 1), (9, 2)], [6, 8, 4, 2, 1], [1, 0, 0, 0, 0]),
                 ([(4, 1), (2, 4)], [1, 1, 1, 1, 1], [2, 1, 0, 1, 0]),
                 ([(32, 1), (16, 2)], [16, 16, 8, 4, 2, 1], [0, 0, 0, 0, 0, 0])]
        for cohorts, ties, byes in cases:
            with self.subTest(cohorts=cohorts):
                plan = plan_cohort_knockout(cohorts)
                self.assertEqual(plan, plan_cohort_knockout(cohorts))
                self.assertEqual([len(stage["ties"]) for stage in plan["rounds"]], ties)
                self.assertEqual([stage["byes"] for stage in plan["rounds"]], byes)
                entries = [stage for size, stage in cohorts for _ in range(size)]
                active = set()
                next_ref = len(entries) + 1
                for number, stage in enumerate(plan["rounds"], 1):
                    arrived = {ref for ref, entry in enumerate(entries, 1) if entry == number}
                    active.update(arrived)
                    self.assertEqual(stage["incoming"], len(arrived))
                    self.assertEqual(stage["entrants"], len(active))
                    for home, away in stage["ties"]:
                        active.remove(home)
                        active.remove(away)
                    active.update(range(next_ref, next_ref + len(stage["ties"])))
                    next_ref += len(stage["ties"])
                self.assertEqual(active, {2 * len(entries) - 1})
                self.assertEqual(plan["matches"], len(entries) - 1)

    def test_invalid_and_oversized(self):
        for cohorts in ([(2, True)], [(2, 0)], [(2, 9)], [(2, "2")]):
            with self.assertRaisesRegex(ValueError, "entry_round"):
                plan_cohort_knockout(cohorts)
        for cohorts in ([(1, 1), (4, 2)], [(2, 2)], [(2, 1), (2, 3)], [(32, 1), (16, 6)]):
            with self.assertRaisesRegex(ValueError, "8 played rounds"):
                plan_cohort_knockout(cohorts)

    def test_extended_capacity_and_carabao_opening(self):
        cases = [([(32, 1), (32, 1)], [32, 16, 8, 4, 2, 1]),
                 ([(24, 1)] * 3 + [(12, 2), (8, 3)], [36, 24, 16, 8, 4, 2, 1]),
                 ([(29, 1)] * 4, [52, 32, 16, 8, 4, 2, 1]),
                 ([(32, 1)] * 4, [64, 32, 16, 8, 4, 2, 1])]
        for cohorts, ties in cases:
            with self.subTest(total=sum(size for size, _ in cohorts)):
                plan = plan_cohort_knockout(cohorts)
                self.assertEqual([len(stage["ties"]) for stage in plan["rounds"]], ties)
                self.assertEqual(plan["matches"], sum(size for size, _ in cohorts) - 1)
        self.assertEqual([min(16, 36 - off) for off in range(0, 36, 16)], [16, 16, 4])
        with self.assertRaisesRegex(ValueError, "2–128"):
            plan_cohort_knockout([(32, 1)] * 4 + [(1, 2)])

    def test_extended_rounds_do_not_change_existing_valid_plans(self):
        plan = plan_cohort_knockout([(12, 1), (18, 2), (16, 3)])
        self.assertEqual(len(plan["rounds"]), 7)
        self.assertEqual(plan["matches"], 45)
        self.assertEqual(plan_cohort_knockout([(24, 1), (24, 1)]), plan_knockout(48))
        plan = plan_cohort_knockout([(32, 1)] * 3 + [(32, 3)])
        self.assertEqual([len(r["ties"]) for r in plan["rounds"]], [48, 24, 28, 14, 7, 3, 2, 1])
        with self.assertRaisesRegex(ValueError, "8 played rounds"):
            plan_cohort_knockout([(32, 1)] * 3 + [(32, 4)])

    def test_original_and_added_divisions_preserve_identity_and_complete_entries(self):
        request = {"kind": "national", "code": "CHILE_D1_CUP", "original": {"cid": 56, "reg": 68},
                   "format": "knockout", "divisions": [{"added": "Lower"},
                                                        {"original": 67, "entry_round": 2}]}
        regs = {67: regulation(55, 67, "Top", 12, league=True), 68: regulation(56, 68, "Cup", 32)}
        comps = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP")
        regions = {55: 18, 56: 18}
        recipe = {"advanced_domestic_cups": [request]}
        cups = B.plan_advanced_domestic_cups(recipe, comps, regs, regions)
        added = [{"name": "Lower", "rid": 350, "cid": 300, "region": 18, "clubs": 13}]
        current = {350: {"cid": 300, "edition": 2027, "clubs": list(range(13, 0, -1))},
                   67: {"cid": 55, "edition": 2027, "clubs": list(range(15, 27))}}
        prior = {67: {"cid": 55, "edition": 2026, "complete": True,
                      "clubs": list(range(14, 26)), "standings": [14, *range(25, 14, -1)]}}
        owners = {68: {"cid": 56, "code": request["code"], "suppress_stock": True}}
        with patch.object(B, "game_leagues", return_value=[(67, 55, "Top", prior[67]["clubs"])]):
            B.plan_domestic_participants(cups, recipe, None, added, regs, regions)
            with self.assertRaisesRegex(B.BuildError, "entry_round requires"):
                B.plan_domestic_participants([{"code": request["code"], "cid": 56}],
                                             recipe, None, added, regs, regions)
        cup = cups[0]
        self.assertEqual(cup["participant_count"], 25)
        self.assertEqual(cup["knockout"], plan_cohort_knockout([(13, 1), (12, 2)]))
        words = knockout_payload(cup, owners, 68, 2027, current, prior)
        self.assertEqual(words[:5], [2, 56, 68, 2027, 25])
        self.assertEqual(words[5:30], [*range(1, 14), *range(15, 27)])
        self.assertEqual(words[30:55], [1] * 13 + [2] * 12)
        removed = dict(request, divisions=[{"added": "Lower"}, {"original": 67, "top": 9}])
        with self.assertRaisesRegex(B.BuildError, "Top N"):
            B.plan_advanced_domestic_cups({"advanced_domestic_cups": [removed]}, comps, regs, regions)
        B.require_advanced_domestic_cup_runtime(cups, fl27=True)


def run_native():
    root = Path(__file__).resolve().parent / "native"
    direct = os.environ.get("CC")
    zig = os.environ.get("ZIG") or (None if direct else shutil.which("zig"))
    if not direct and not zig:
        raise SystemExit("CC or Zig is required for the native knockout fixture")
    compiler = [direct] if direct else [zig, "cc"]
    lines = [str(len(FIELDS))]
    for i, count in enumerate(FIELDS):
        cup, owners, current = fixture(count, cid=56 + i, reg=68 + i)
        words = knockout_payload(cup, owners, 68 + i, 2027, current)
        lines.append(" ".join(map(str, [len(words), *words])))
    with tempfile.TemporaryDirectory(prefix="domestic-knockout-") as folder:
        exe = Path(folder) / "domestic_knockout.exe"
        subprocess.run([*compiler, "-O2", "-fno-sanitize=undefined",
                        str(root / "test_domestic_knockout.c"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], input="\n".join(lines) + "\n", text=True, check=True)
        runner = Path(folder) / "domestic_runner.exe"
        subprocess.run([*compiler, "-O2", "-fno-sanitize=undefined",
                        str(root / "test_domestic_runner.c"), "-o", str(runner)], check=True)
        for args in ([], ["wide"]):
            subprocess.run([str(runner), *args], check=True)
        pairs = [([(13, 1), (9, 2)], [(30, 1), (16, 2)]),
                 ([(32, 1)] * 2, [(29, 1)] * 4),
                 ([(24, 1)] * 3 + [(12, 2), (8, 3)], [(32, 1)] * 4),
                 ([(24, 1)] * 3 + [(12, 2), (8, 5)], [(32, 1)] * 3 + [(32, 3)])]
        for pair in pairs:
            lines = []
            for cohorts, cid, reg in zip(pair, (56, 301), (68, 510)):
                cup, owners, _ = fixture(sum(size for size, _ in cohorts), cid=cid, reg=reg)
                divisions, current, first = [], {}, 1
                for i, (size, stage) in enumerate(cohorts):
                    divisions.append({"reg": 67 + i, "cid": 45 + i, "clubs": size, "entry_round": stage})
                    current[67 + i] = {"edition": 2027, "cid": 45 + i, "clubs": list(range(first, first + size))}
                    first += size
                cup.update(divisions=divisions, knockout=plan_cohort_knockout(cohorts))
                words = knockout_payload(cup, owners, reg, 2027, current)
                lines.append(" ".join(map(str, [len(words), *words])))
            subprocess.run([str(runner), "capacity"], input="\n".join(lines) + "\n", text=True, check=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--native"]:
        run_native()
    else:
        unittest.main()
