"""Offline qualification and Classic-owner regressions for Domestic cup management."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

from modstudio import qualification_data as Q
from modstudio.pages.cup_editors import CupConflict
from modstudio.pages.cup_removal import participation_cleanup, qualification_reassignments
from modstudio.pages.domestic_links import league_cup_links
from modstudio.project import rename_in
from test_advanced_domestic_cups import competition, regulation

B = Q.B


class DomesticManagement(TestCase):
    def setUp(self):
        self.project = SimpleNamespace(base=None, confeds={"Albania": 2, "Andorra": 2, "Mexico": 6})

    def league(self, name, country, places, **fields):
        return dict(name=name, country=country, clubs=12, cup=True, europe=places, **fields)

    def test_norwegian_cup_rejects_parallel_division_links(self):
        top = {"name": "Eliteserien", "cup": True}
        second = {"name": "First Division", "above": "Eliteserien"}
        third = {"name": "Second Division", "above": "First Division", "cup_join": True}
        leagues = {row["name"]: row for row in (top, second, third)}
        self.assertEqual(participation_cleanup(leagues, {"Eliteserien"}), (("Eliteserien", "Second Division"),))
        leagues["Parallel"] = {"name": "Parallel", "above": "First Division"}
        with self.assertRaisesRegex(CupConflict, "ambiguous"):
            participation_cleanup(leagues, {"Eliteserien"})

    def test_multiple_countries_keep_destination_and_use_open_positions(self):
        alba = self.league("Alba", "Albania", [[1, 0], [2, 2], [3, 2], [0, 2]])
        ando = self.league("Ando", "Andorra", [[1, 1], [0, 2], [0, 12], [4, 12]], europe_pre=[[0, 12]])
        recipe = dict(leagues=[alba, ando])
        before = deepcopy(recipe)
        changes, moves = qualification_reassignments(self.project, recipe, {"Ando", "Alba"})
        self.assertEqual(recipe, before)
        proposed = Q.preview(recipe, changes)
        self.assertEqual(proposed["leagues"][0]["europe"], [[1, 0], [2, 2], [3, 2], [4, 2]])
        self.assertEqual(proposed["leagues"][1]["europe"], [[1, 1], [2, 2], [3, 12], [4, 12]])
        self.assertEqual(proposed["leagues"][1]["europe_pre"], [[3, 12]])
        self.assertEqual(len(moves), 3)

    def test_no_open_rank_and_legacy_path_are_blocked(self):
        league = self.league("Alba", "Albania", [[0, 2], *([rank, 2] for rank in range(1, 13))])
        with self.assertRaisesRegex(CupConflict, "too few open positions"):
            qualification_reassignments(self.project, {"leagues": [league]}, {"Alba"})
        with self.assertRaisesRegex(CupConflict, "legacy CONCACAF"):
            qualification_reassignments(self.project, {"leagues": [league], "concacaf": {"sources": {"cup": ["cup:Alba"]}}}, {"Alba"})

    def test_structured_concacaf_reassignment_keeps_entry_stages(self):
        recipe = {"leagues": [self.league("Liga", "Mexico", [])],
                  "concacaf": {"version": 3, "modules": {},
                               "champions_access": {"round_of_16": [{"source": "cup:Liga", "rank": 1}],
                                                    "round_one": [{"source": "Liga", "rank": 1}]}}}
        changes, moves = qualification_reassignments(self.project, recipe, {"Liga"})
        self.assertEqual(len(moves), 1)
        self.assertEqual(Q.preview(recipe, changes)["concacaf"]["champions_access"], {
            "round_of_16": [{"source": "Liga", "rank": 2}], "round_one": [{"source": "Liga", "rank": 1}]})

    def test_classic_owner_is_resolved_only_for_planning(self):
        host = self.league("Alba", "Albania", [[0, 2]], cup_name="Existing National Cup")
        request = {"kind": "national", "code": "FL_ADV_C_ALBA", "classic": {"source": "ours", "host": "Alba"},
                   "format": "knockout", "divisions": [{"added": "Alba"}]}
        recipe = dict(leagues=[host], advanced_domestic_cups=[request])
        before = deepcopy(recipe)
        planned = B.plan_advanced_domestic_cups(recipe, b"", {}, {})
        with patch.object(B, "game_leagues", return_value=[]):
            B.plan_domestic_participants(planned, recipe, None, [dict(name="Alba", rid=600, cid=501, region=7, clubs=12)], {}, {})
        self.assertEqual((planned[0]["name"], planned[0]["ownership"], planned[0]["participant_count"]),
                         ("Existing National Cup", "classic-planning", 12))
        self.assertEqual(recipe, before)
        with self.assertRaisesRegex(B.BuildError, "outside this stage"):
            B.require_advanced_domestic_cup_runtime([request], fl27=True)
        with patch.object(B.M, "load", return_value=b""):
            with self.assertRaisesRegex(B.BuildError, "ledger"):
                B.stage_advanced_domestic_cups({"advanced_domestic_cups": planned}, None, legacy_regs=[])
        self.assertEqual(B.plan_advanced_domestic_cups(dict(recipe, advanced_domestic_cups=[]), b"", {}, {}), [])
        with self.assertRaisesRegex(B.BuildError, "two plans"):
            B.plan_advanced_domestic_cups(dict(recipe, advanced_domestic_cups=[request, dict(request, code="FL_ADV_SECOND")]), b"", {}, {})

    def test_added_and_game_classic_league_cups_keep_their_registration_anchor(self):
        game = {"kind": "league", "code": "FL_ADV_C_GAME", "classic": {"source": "game", "host": 67}}
        ours = {"kind": "league", "code": "FL_ADV_C_LOCAL", "classic": {"source": "ours", "host": "Alba"}}
        host = self.league("Alba", "Albania", [], league_cup=True, league_cup_name="Classic League Cup")
        recipe = {"leagues": [host], "game_cups": [{"league": "67", "name": "Game Classic"}],
                  "advanced_domestic_cups": [game, ours]}
        comp, regs = competition(55, "CHILE_D1_LEAGUE"), {67: regulation(55, 67, "Test League", 16, league=True)}
        result = B.plan_advanced_domestic_cups(recipe, comp, regs, {55: 18})
        self.assertEqual([row["name"] for row in result], ["Game Classic", "Classic League Cup"])
        recipe["game_cups"][0]["league_cup"] = False
        with self.assertRaisesRegex(B.BuildError, "slot is unavailable"):
            B.plan_advanced_domestic_cups(recipe, comp, regs, {55: 18})

    def test_league_relationships_read_shared_configuration_and_follow_rename(self):
        host = self.league("Alba", "Albania", [[0, 2]], supercup=True, cup_name="Alba Cup")
        lower = dict(name="Lower", country="Albania", above="Alba", clubs=12)
        request = {"kind": "national", "code": "FL_ADV_TEST", "classic": {"source": "ours", "host": "Alba"},
                   "divisions": [{"added": "Alba"}, {"added": "Lower", "top": 6, "entry_round": 2}]}
        self.project.recipe = dict(leagues=[host, lower], advanced_domestic_cups=[request])
        self.assertEqual([(link.kind, link.mode) for link in league_cup_links(self.project, host)],
                         [("national", "Advanced"), ("super", "Classic")])
        self.assertEqual([(link.key, link.relation) for link in league_cup_links(self.project, lower)],
                         [(("ours", "Alba", 0), "Best Placed Teams · 6 · Round 2")])
        host["name"] = "Alba Revised"
        rename_in(self.project.recipe, "Alba", "Alba Revised")
        self.assertEqual(request["classic"]["host"], "Alba Revised")
        self.assertEqual(request["divisions"][0]["added"], "Alba Revised")


if __name__ == "__main__":
    main()
