"""Offline identity and safety checks using small in-memory competition tables."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import leaguebuilder as B
import fl26world as W
import idledger
import mkleague as M


def competition(cid, code):
    row = bytearray(M.COMP)
    M.set_comp_cid(row, cid)
    M.put(row, M.CODE_OFF, code, M.COMP - M.CODE_OFF)
    return bytes(row)


def regulation(cid, rid, name, teams, *, league=False):
    row = bytearray(M.REG)
    M.set_reg_cid(row, cid)
    row[M.R_ID:M.R_ID + 2] = rid.to_bytes(2, "little")
    row[M.R_TYPE] = 4 if league else 3
    row[M.R_TEAMS] = teams
    M.put_names(row, 0, name)
    if league:
        M.set_tier(row, 1)
    return bytes(row)


class DomesticCupIdentity(unittest.TestCase):
    def setUp(self):
        self.comps = b"".join(competition(cid, code) for cid, code in (
            (55, "CHILE_D1_LEAGUE"), (56, "CHILE_D1_CUP"),
            (57, "CHILE_SUPER_CUP"), (59, "ARGENTINA_D1_LEAGUE"),
            (60, "ARGENTINA_D1_CUP"), (61, "FL_ADV_TAKEN"), (112, "BELGIUM_CUP")))
        self.regs = {
            67: regulation(55, 67, "Liga de Primera", 18, league=True),
            68: regulation(56, 68, "Copa Chile", 32),
            69: regulation(57, 69, "Supercopa", 2),
            70: regulation(59, 70, "Liga Profesional", 20, league=True),
            71: regulation(60, 71, "Copa Argentina", 32),
            80: regulation(61, 80, "Already used", 32),
            122: regulation(112, 122, "Belgian Cup", 16),
        }
        self.regions = {55: 18, 56: 18, 57: 18, 59: 17, 60: 17, 61: 17, 112: 8}
        self.original = {"kind": "national", "code": "CHILE_D1_CUP", "original": {"cid": 56, "reg": 68}}
        self.new = {"kind": "league", "code": "FL_ADV_TEST", "name": "New League Cup"}

    def resolve(self, *requests):
        return B.plan_advanced_domestic_cups(
            {"advanced_domestic_cups": list(requests)}, self.comps, self.regs, self.regions)

    def test_original_and_new_identity_without_stock_mutation(self):
        before = self.comps, deepcopy(self.regs), dict(self.regions)
        self.assertEqual(self.resolve(self.original, self.new), [
            {"ownership": "customized-original", "kind": "national", "code": "CHILE_D1_CUP",
             "cid": 56, "reg": 68, "name": "Copa Chile"},
            {"ownership": "advanced-generated", "kind": "league", "code": "FL_ADV_TEST",
             "name": "New League Cup"},
        ])
        self.assertEqual((self.comps, self.regs, self.regions), before)
        self.assertEqual(B.home_cup(self.regs, self.regions, 18), 68)
        self.assertEqual(B.home_cup(self.regs, self.regions, 17), 71)
        self.assertEqual(self.resolve(dict(self.new, kind="national"))[0]["kind"], "national")

    def test_legacy_paths_need_no_opt_in(self):
        legacy = {"game_cups": [{"league": 67, "league_cup": True}],
                  "game_europe": {"67": [[0, 3]]}}
        before = deepcopy(legacy)
        self.assertEqual(B.plan_advanced_domestic_cups(legacy, None, None, None), [])
        self.assertEqual(legacy, before)
        self.assertEqual(self.resolve(), [])
        B.require_advanced_domestic_cup_runtime([])

    def test_builder_rejects_knockout_rules_without_a_definitive_tie_break(self):
        for extra_time in (True, False):
            draft = {"advanced_domestic_cups": [dict(self.original, format="knockout", divisions=[{"original": 67}],
                                                   round_rules=[{"extra_time": extra_time, "penalties": False}] * 5)]}
            cups = B.plan_advanced_domestic_cups(draft, self.comps, self.regs, self.regions)
            with patch.object(B, "game_leagues", return_value=[(67, 55, "Liga de Primera", list(range(18)))]):
                with self.assertRaisesRegex(B.BuildError, "Penalties are required"):
                    B.plan_domestic_participants(cups, draft, "unused", [], self.regs, self.regions)

    def test_generated_classic_slots_have_no_in_place_advanced_route(self):
        for kind, code in (("national", "FL_ALBANIA_CUP"), ("league", "FL_G067_LCUP")):
            with self.subTest(kind=kind):
                # These rows are allocated by Classic later, outside the shipped tables.
                with self.assertRaisesRegex(B.BuildError, "no longer matches the original tables"):
                    self.resolve({"kind": kind, "code": code, "original": {"cid": 130, "reg": 255}})
                with self.assertRaisesRegex(B.BuildError, "FL_ADV_"):
                    self.resolve({"kind": kind, "code": code, "name": "Generated Classic cup"})

    def test_recipe_round_trip_keeps_the_opt_in(self):
        settings = {"advanced_domestic_cups": [self.original, self.new],
                    "game_europe": {"67": [[0, 3]]}}
        plan = {"world": "DomesticFixture", "settings": settings,
                "advanced_domestic_cups": self.resolve(self.original, self.new)}
        with patch("mkflags.table"):
            recipe = B.recipe_from_plan(plan, None)
        for key, value in settings.items():
            self.assertEqual(recipe[key], value)
            self.assertIsNot(recipe[key], value)

    def test_duplicate_and_stale_ownership_is_rejected(self):
        with self.assertRaisesRegex(B.BuildError, "listed twice"):
            self.resolve(self.original, self.original)
        with self.assertRaisesRegex(B.BuildError, "listed twice"):
            self.resolve(self.new, self.new)
        with self.assertRaisesRegex(B.BuildError, "no longer matches"):
            self.resolve(dict(self.original, original={"cid": 60, "reg": 68}))
        with self.assertRaisesRegex(B.BuildError, "no longer matches"):
            self.resolve(dict(self.original, code="OUTDATED_D1_CUP"))
        with self.assertRaisesRegex(B.BuildError, "existing competition code"):
            self.resolve(dict(self.new, code="FL_ADV_TAKEN"))

    def test_guard_rejects_other_stock_types_and_unknown_options(self):
        with self.assertRaisesRegex(B.BuildError, "supported original National Cup"):
            self.resolve({"kind": "national", "code": "CHILE_SUPER_CUP", "original": {"cid": 57, "reg": 69}})
        with self.assertRaisesRegex(B.BuildError, "supported original National Cup"):
            self.resolve(dict(self.original, kind="league"))
        with self.assertRaisesRegex(B.BuildError, "retain the original"):
            self.resolve(dict(self.original, name="Rename"))
        with self.assertRaisesRegex(B.BuildError, "FL_ADV_"):
            self.resolve(dict(self.new, code="FL_G067_LCUP"))
        with self.assertRaisesRegex(B.BuildError, "must be a list"):
            B.plan_advanced_domestic_cups({"advanced_domestic_cups": None}, None, None, None)

    def test_build_refuses_an_incomplete_identity_before_runtime_or_io(self):
        for plan in ({"advanced_domestic_cups": self.resolve(self.original, self.new)},
                     {"settings": {"advanced_domestic_cups": [self.original]}}):
            with self.subTest(plan=plan), patch.object(B, "check_newlife_runtime") as runtime:
                with self.assertRaisesRegex(B.BuildError, "requires the knockout format and divisions"):
                    B.build(plan, None, None)
                runtime.assert_not_called()
        with self.assertRaisesRegex(B.BuildError, "must be a list"):
            B.build({"settings": {"advanced_domestic_cups": None}}, None, None)

    def test_staged_writes_preserve_unrelated_rows_and_pin_rebuilds(self):
        other = dict(self.new, code="FL_ADV_OTHER", name="Other Cup")
        plan = {"advanced_domestic_cups": self.resolve(self.original, self.new, other),
                "game_europe": [(68, 0, 3, 67)],
                "cup_ids": {"ccup:LEGACY": {"cid": 130, "reg": 255}},
                "id_spent": {"cids": [131], "rids": [256]}}
        entries = []
        for eid, cid in enumerate((56, 60, 56, 57), 1):
            row = bytearray(M.ENT)
            M.set_ent_cid(row, cid)
            row[M.E_EID] = eid
            entries.append(bytes(row))
        source = (self.comps, b"".join(self.regs.values()), b"".join(entries))
        with TemporaryDirectory(prefix="advanced-cups-") as tmp:
            M.write_tables(tmp, *source)
            db = Path(tmp) / "common" / "etc" / "pesdb"
            before = deepcopy(plan)
            result, ids, owners = B.stage_advanced_domestic_cups(plan, db, legacy_regs={257})
            self.assertEqual(plan, before)
            self.assertEqual(owners[68], {"cid": 56, "code": "CHILE_D1_CUP", "suppress_stock": True})
            self.assertEqual(len(owners), 3)
            self.assertTrue(all(not owners[pair["reg"]]["suppress_stock"] for pair in ids.values()))
            world = Path(tmp) / "fl26world.txt"
            W.write_world(world, "OwnershipFixture", [], uefa=plan["game_europe"], domestic_owners=owners)
            text = world.read_text(encoding="utf-8")
            self.assertIn("domestic_owner 1 3 56:68:1,", text)
            self.assertIn("uefa 68 0 3 67", text)
            self.assertTrue(all(pair["cid"] not in (130, 131) and pair["reg"] not in (255, 256, 257)
                                for pair in ids.values()))
            self.assertEqual(bytes(result[0][:len(source[0])]), source[0])
            stock_regs = bytearray(source[1])
            stock_regs[list(self.regs).index(68) * M.REG + M.R_TEAMS] &= 0xc0
            self.assertEqual(result[1][:len(stock_regs)], stock_regs)
            self.assertEqual(result[2], entries[1] + entries[3])
            for key, pair in ids.items():
                idx = M.find_code(result[0], key.partition(":")[2])
                self.assertEqual(M.comp_cid(result[0], idx * M.COMP), pair["cid"])
                row = next(result[1][i:i + M.REG] for i in range(0, len(result[1]), M.REG)
                           if B.u16(result[1], i + M.R_ID) == pair["reg"])
                self.assertEqual(M.reg_cid(row), pair["cid"])
                self.assertEqual(row[M.R_TEAMS] & 0x3f, 0)
            names = ("Competition.bin", "CompetitionRegulation.bin", "CompetitionEntry.bin")
            self.assertEqual(tuple(M.load(db, name) for name in names), source)
            candidate = Path(tmp) / "candidate"
            M.write_tables(candidate, *result)
            self.assertEqual(tuple(M.load(candidate / "common" / "etc" / "pesdb", name) for name in names), result)
            ledger = {"format": 1, "plan": {"cup_ids": plan["cup_ids"] | ids}, "spent": plan["id_spent"]}
            rebuilt = dict(plan, prev_cup_ids=ledger["plan"]["cup_ids"], id_spent=idledger.spent_of(ledger),
                           advanced_domestic_cups=list(reversed(plan["advanced_domestic_cups"])))
            rebuilt_tables, new_ids, rebuilt_owners = B.stage_advanced_domestic_cups(rebuilt, db, legacy_regs={257})
            self.assertEqual(new_ids, ids)
            self.assertEqual(rebuilt_tables, result)
            self.assertEqual(rebuilt_owners, owners)
            self.assertEqual(idledger.compare(idledger.of_ledger(ledger),
                                             idledger.ids_of({"cup_ids": plan["cup_ids"] | new_ids}, {})), {})
            with self.assertRaisesRegex(B.BuildError, "existing owner"):
                B.stage_advanced_domestic_cups(plan, db, legacy_regs={68})
            with self.assertRaisesRegex(B.BuildError, "cannot keep its pinned IDs"):
                B.stage_advanced_domestic_cups(rebuilt, db, legacy_regs={ids["advanced:FL_ADV_TEST"]["reg"]})
            with self.assertRaisesRegex(B.BuildError, "existing competition code"):
                collision = dict(plan, advanced_domestic_cups=[dict(self.resolve(self.new)[0], code="FL_ADV_TAKEN")])
                B.stage_advanced_domestic_cups(collision, db, legacy_regs=())
            self.assertEqual(tuple(M.load(db, name) for name in names), source)


if __name__ == "__main__":
    unittest.main()
