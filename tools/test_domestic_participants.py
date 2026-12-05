from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from domestic_participants import select_participants
import leaguebuilder as B
import mkleague as M
from test_advanced_domestic_cups import competition, regulation


class DomesticParticipants(unittest.TestCase):
    def setUp(self):
        self.regs = {67: regulation(55, 67, "Top", 22, league=True),
                     68: regulation(56, 68, "Cup", 32),
                     70: regulation(59, 70, "Foreign", 22, league=True)}
        self.original = [(67, 55, "Top", list(range(1, 23))),
                         (70, 59, "Foreign", list(range(50, 72)))]
        self.added = [{"name": "Division Two", "rid": 350, "cid": 140, "region": 18, "clubs": 24},
                      {"name": "Exhibition", "rid": 351, "cid": 141, "region": 18, "clubs": 4, "exhibition": True}]
        self.regions = {55: 18, 56: 18, 59: 17}
        self.original_source = {"original": 67}
        self.added_source = {"added": "division two"}

    def plan(self, *sources):
        cup = {"code": "CHILE_D1_CUP", "cid": 56, "reg": 68, "ownership": "customized-original"}
        recipe = {"advanced_domestic_cups": [{"code": cup["code"], "divisions": list(sources)}]}
        with patch.object(B, "game_leagues", return_value=self.original):
            B.plan_domestic_participants([cup], recipe, None, self.added, self.regs, self.regions)
        return cup

    def snapshots(self, edition):
        return {67: {"cid": 55, "edition": edition, "clubs": list(range(22, 0, -1))},
                350: {"cid": 140, "edition": edition, "clubs": list(range(23, 47))}}

    def test_national_role_occupied_by_stock_legacy_or_pending_advanced(self):
        def run(reg, count):
            cups = [{"code": str(i), "kind": "national", "ownership": "advanced-generated"} for i in range(count)]
            recipe = {"advanced_domestic_cups": [dict(c, divisions=[{"original": reg}]) for c in cups]}
            with patch.object(B, "game_leagues", return_value=self.original):
                B.plan_domestic_participants(cups, recipe, None, self.added, self.regs, self.regions)

        with self.assertRaisesRegex(B.BuildError, "National Cup already"):
            run(67, 1)
        run(70, 1)
        with self.assertRaisesRegex(B.BuildError, "National Cup already"):
            run(70, 2)
        self.added.append(dict(name="Legacy top", rid=370, cid=180, region=17, clubs=16, own_cup={"name": "Legacy Cup"}))
        with self.assertRaisesRegex(B.BuildError, "National Cup already"):
            run(70, 1)

    def test_all_default_and_mixed_non_power_of_two_counts(self):
        for sources, count in (((self.original_source,), 22),
                               ((self.original_source, self.added_source), 46),
                               ((self.original_source, dict(self.added_source, top=10)), 32)):
            with self.subTest(count=count):
                plan = self.plan(*sources)
                self.assertEqual(plan["participant_count"], count)
                current = self.snapshots(2027)
                past = {350: {**current[350], "edition": 2026, "complete": True,
                              "standings": list(range(46, 22, -1))}}
                cohorts = select_participants(plan["divisions"], 2027, current, past)
                self.assertEqual(cohorts[0], (67, list(range(1, 23))))
                self.assertEqual(sum(len(clubs) for _, clubs in cohorts), count)
                if count == 32:
                    self.assertEqual(cohorts[1], (350, list(range(46, 36, -1))))

    def test_promotion_and_relegation_refresh_both_modes(self):
        cup = self.plan(dict(self.original_source, top=2), self.added_source)
        current = self.snapshots(2027)
        prior = {67: {**deepcopy(current[67]), "edition": 2026, "complete": True,
                      "standings": list(range(1, 23))}}
        current[67]["clubs"].remove(1)
        current[67]["clubs"].append(46)
        current[350]["clubs"].remove(46)
        current[350]["clubs"].append(1)
        cohorts = select_participants(cup["divisions"], 2027, current, prior)
        self.assertEqual(cohorts[0], (67, [2, 3]))
        self.assertEqual(cohorts[1], (350, [1, *range(23, 46)]))
        reversed_cup = self.plan(self.added_source, self.original_source)
        self.assertEqual(select_participants(reversed_cup["divisions"], 2027, current)[0][0], 350)

    def test_single_partial_division_uses_sporting_order(self):
        divisions = self.plan(dict(self.added_source, top=22))["divisions"]
        current = self.snapshots(2027)
        past = {350: {**current[350], "edition": 2026, "complete": True, "standings": list(range(46, 22, -1))}}
        self.assertEqual(select_participants(divisions, 2027, current, past), [(350, list(range(46, 24, -1)))])

    def test_invalid_sources_and_limits(self):
        for sources, error in (
            ((), "select at least one"),
            (({"added": "Exhibition"},), "unsupported"),
            (({"original": 68},), "unsupported"),
            (({"original": 70},), "domestic region"),
            ((self.original_source, self.original_source), "duplicate"),
            ((dict(self.added_source, top=25),), "Top N"),
            ((dict(self.added_source, top=True),), "Top N"),
            ((dict(self.added_source, top=0),), "Top N"),
        ):
            with self.subTest(sources=sources), self.assertRaisesRegex(B.BuildError, error):
                self.plan(*sources)

    def test_first_season_stale_and_incomplete_evidence(self):
        divisions = self.plan(dict(self.original_source, top=22), self.added_source)["divisions"]
        current = self.snapshots(2027)
        final = {**current[67], "edition": 2026, "complete": True, "standings": list(range(1, 23))}
        for past, error in (
            ({}, "completed previous"),
            ({67: dict(final, edition=2025)}, "completed previous"),
            ({67: dict(final, complete=False)}, "completed previous"),
            ({67: dict(final, standings=list(range(1, 22)))}, "Incomplete final"),
            ({67: dict(final, standings=list(range(1, 22)), clubs=list(range(1, 22)))}, "Incomplete final"),
        ):
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                select_participants(divisions, 2027, current, past)
        modified = deepcopy(current)
        modified[67]["clubs"][0] = 99
        with self.assertRaisesRegex(ValueError, "Not enough ranked"):
            select_participants(divisions, 2027, modified, {67: final})
        modified[67]["clubs"][0] = 23
        with self.assertRaisesRegex(ValueError, "Duplicate participant"):
            select_participants(divisions, 2027, modified, {67: final})
        with self.assertRaisesRegex(ValueError, "current-edition"):
            select_participants(divisions, 2028, current, {67: final})

    def test_staging_validates_membership_without_populating_cup(self):
        cup = self.plan(self.original_source, self.added_source)
        comp = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP") + competition(140, "D2")
        regs = self.regs[67] + self.regs[68] + regulation(140, 350, "Division Two", 24, league=True)
        entries = bytearray()
        for reg, row in self.snapshots(2027).items():
            for team in row["clubs"]:
                entry = bytearray(M.ENT)
                M.set_ent_cid(entry, row["cid"])
                entry[:4] = team.to_bytes(4, "little")
                entries += entry
        with TemporaryDirectory() as folder:
            db = Path(folder) / "common/etc/pesdb"
            plan = {"advanced_domestic_cups": [cup]}
            M.write_tables(folder, comp, regs, entries)
            tables, _, owners = B.stage_advanced_domestic_cups(plan, db, legacy_regs=())
            self.assertEqual(tables[2], entries)
            self.assertEqual(owners[68]["cid"], 56)
            entries[-M.ENT:-M.ENT + 4] = (1).to_bytes(4, "little")
            M.write_tables(folder, comp, regs, entries)
            with self.assertRaisesRegex(B.BuildError, "Duplicate participant"):
                B.stage_advanced_domestic_cups(plan, db, legacy_regs=())


if __name__ == "__main__":
    unittest.main()
