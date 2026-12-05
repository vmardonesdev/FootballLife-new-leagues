"""Offline Domestic UI, using real planner functions and disposable metadata."""

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import tempfile
from contextlib import ExitStack
from threading import Event
from unittest.mock import Mock, patch

from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QDialogButtonBox, QLabel, QLineEdit

from test_cups_page import App, B, Cups, activate_cups, ok, qa, recipe
from test_advanced_domestic_cups import competition, regulation
from modstudio.pages import domestic as D


TOP = D.Division(("original", 67), "Liga de Primera", "Chile", 4, "calendar", 16)
LOWER = D.Division(("added", "Primera B"), "Primera B", "Chile", 4, "calendar", 12)
ORIGINAL = D.Competition(("original", 56), "Copa Chile", "Chile", 4, 56, 68, "CHILE_D1_CUP", True)
SUPER = D.Competition(("original", 80), "Supercopa", "Chile", 4, 80, 93, "CHILE_SUPER_CUP")
FIJI = D.Competition(("original", 81), "Fiji Cup", "Fiji", 5, 81, 94, "FIJI_CUP")
NZ = D.Competition(("original", 82), "New Zealand Cup", "New Zealand", 5, 82, 95, "NZ_CUP")
GAME = [(67, 55, "Liga de Primera", list(range(1, 17)))]
REGS = {67: regulation(55, 67, "Liga de Primera", 16, league=True), 68: regulation(56, 68, "Copa Chile", 32)}
COMPS = competition(55, "CHILE_D1_LEAGUE") + competition(56, "CHILE_D1_CUP")
REGIONS = {55: 18, 56: 18}


def preview(draft, base, _player_check):
    cups = B.B.plan_advanced_domestic_cups(draft, COMPS, REGS, REGIONS)
    B.B.plan_domestic_participants(cups, draft, base, [dict(name="Primera B", rid=370, cid=305, region=18, clubs=12)],
                                   REGS, REGIONS)
    return {c["code"]: c for c in cups}


def controls(fl27):
    app = App()
    app.project.path = None
    app.project.recipe = recipe()
    app.project.recipe["leagues"][1]["country"] = "Other Test"
    app.project.confeds["Chile"] = 4
    app.project.confeds.update({"Fiji": 7, "New Zealand": 7})
    app.project._forget()
    page = app.cups = Cups(app)
    page.resize(1120, 680)
    page.show()
    page.shown()
    qa.processEvents()
    return app, page, page.domestic_section["editor"]


def complete(editor, queued):
    editor._timer.stop()
    editor.check_plan()
    fn, done = queued.pop(0)
    done(fn(None))


def metric(editor, index):
    return editor.metrics.cards[index].value.text()


def run():
    queued = []
    with ExitStack() as stack:
        for obj, name, kwargs in (
            (D, "domestic_catalog", {"return_value": ([TOP, LOWER], [ORIGINAL, SUPER, FIJI, NZ], {67: "Chile"})}),
            (D, "competition_preview", {"side_effect": preview}),
            (D, "run_job", {"side_effect": lambda fn, done, failed: queued.append((fn, done))}),
            (B.B, "game_leagues", {"return_value": GAME}),
            (B.B, "game_tops", {"return_value": [(67, "Liga de Primera", True)]}),
        ):
            stack.enter_context(patch.object(obj, name, **kwargs))
        platform = stack.enter_context(patch.object(D, "is_27", return_value=True))
        app, page, editor = controls(True)
        section = page.domestic_section
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        ok("search contains one Domestic competition tree and a resizable detail splitter",
           editor.splitter.count() == 3 and editor.items[ORIGINAL.key].parent().text(0) == "Chile"
           and editor.splitter.widget(2) is editor.overview)
        ok("Pacific countries use the shared Oceania group",
           all(editor.items[c.key].parent().parent().text(0) == "Oceania" for c in (FIJI, NZ)))
        icon = QPixmap(30, 20)
        icon.fill()
        with patch.object(D.league_artwork, "for_game", return_value=type("Artwork", (), {
                "preview": lambda _self, cid, _size: icon if cid == ORIGINAL.cid else None})()):
            editor.update_artwork()
        ok("visible leaves and the permanent header use shared competition artwork",
           not editor.items[ORIGINAL.key].icon(0).isNull() and editor.heading_logo.isVisible())
        editor.flag_cache = type("Flags", (), {"icons": {("Fiji", 0): QIcon(icon)}})()
        editor.update_flags()
        ok("country rows use cached flag previews", not editor.items[FIJI.key].parent().icon(0).isNull())
        editor.tree.setCurrentItem(editor.items[FIJI.key])
        ok("persistent header uses the same cached flag", editor.heading_flag.isVisible()
           and not editor.heading_flag.pixmap().isNull())
        editor.flag_cache = None
        ok("disabled potential cups stay out of the tree",
           any(not c.enabled for c in editor._legacy) and
           all(c.key not in editor.items for c in editor._legacy if not c.enabled))
        ok("Add Cup sits between Apply and More",
           page.actions.indexOf(page.add_cup) == page.actions.indexOf(page.apply_button) + 1
           and page.actions.indexOf(page.more_button) == page.actions.indexOf(page.add_cup) + 1
           and page.add_cup.objectName() == "primary")
        page.show_international()
        ok("International has no Domestic Add Cup action", page.add_cup.isHidden())
        page.show_domestic()
        editor.search.setText("Supercopa")
        ok("search filters across both legacy and original competition leaves",
           editor.items[ORIGINAL.key].isHidden() and not editor.items[SUPER.key].isHidden())
        editor.search.clear()
        editor.tree.setCurrentItem(editor.items[SUPER.key])
        ok("Super Cup identity is visible with advanced management disabled", not editor.opt_in.isEnabled())
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        dialog = D.AddCupDialog(editor, editor.creation_catalog())
        ok("Chile offers League Cup creation and explains unavailable National and Super Cup roles",
           dialog.selected_kind() == "league"
           and all(not dialog.type_options[k].isEnabled() for k in ("national", "super"))
           and "Chile already has a National Cup" in dialog.type_notes["national"].text()
           and "Chile already has a Super Cup" in dialog.type_notes["super"].text())
        dialog.close()
        editor.divisions = [*editor.divisions, D.Division(("added", "Fixture Top"), "Fixture Top", "Fiji", 7, clubs=16)]
        pending = editor.create_competition("Fiji", "national", "Fiji fixture")
        editor.set_field("divisions", [])
        ok("an incomplete pending National Cup retains its country and blocks duplicate creation",
           editor.create_competition("Fiji", "national", "Duplicate Fiji fixture") is None
           and editor.draft()["added_countries"][pending] == "Fiji")
        with patch.object(D, "ask", return_value=True):
            editor.remove_competition()
        editor._timer.stop()
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        editor.opt_in.setChecked(True)
        ok("manual check lives beside status in the overview", editor.overview.isAncestorOf(editor.check)
           and not editor.tabs.isAncestorOf(editor.check))
        ok("original can be opted in without being deletable or changing its identity",
           page.remove_cup not in page.more_button.menu().actions()
           and editor.requests[ORIGINAL.code]["original"] == {"cid": 56, "reg": 68})
        ok("approved internal tabs present", [editor.tabs.tabText(i) for i in range(editor.tabs.count())] ==
           ["Basics", "Participants", "Rounds && Rules", "Calendar"])
        ok("ordinary draft editing has not called the planner synchronously", not queued and not editor._plans)
        editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
        complete(editor, queued)
        ok("summary reflects real planner field, rounds and matches", metric(editor, 0) == "16"
           and metric(editor, 2) == "4" and metric(editor, 1) == "15"
           and [stage[0] for stage in editor.flow.signature[-2:]] == ["Final", "Champion"])
        ok("navigating Structure leaves calendar editors unmounted", not editor.date_rows.rowCount())
        editor.tabs.setCurrentIndex(D.CALENDAR_TAB)
        mounted = editor.tabs
        editor.tree.setCurrentItem(editor.items[SUPER.key])
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        ok("returning to the same advanced cup reuses its already mounted tabs", editor.tabs is mounted)
        controls_before, flow_before = editor.round_controls, editor.flow.signature
        editor.check_plan()
        ok("identical checks reuse the completed result with no background job or widget rebuild",
           not queued and editor.round_controls is controls_before and editor.flow.signature is flow_before)
        ok("automatic calendar dates use planner suggestions and preserve null native days",
           editor.round_controls[0][-2].day() is None
           and editor.round_controls[0][-2].edit.specialValueText() != "Automatic")
        ok("single-leg returns have no date editor and show Not applicable",
           editor.round_controls[0][5] is None and editor.date_rows.cellWidget(0, 2).currentWidget().text() == "Not applicable"
           and editor.date_rows.isColumnHidden(2))
        editor.draw_choice.setCurrentIndex(editor.draw_choice.findData("regional"))
        complete(editor, queued)
        ok("regional setup requires club-region evidence", "Load a club-region map" in editor.summary.text())
        ok("draw validation changes retain round controls and do not rerun Builder",
           editor.round_controls is controls_before and D.competition_preview.call_count == 1)
        with patch.object(editor, "plan_inputs", return_value=(*editor.plan_inputs(), "changed native table")):
            complete(editor, queued)
        ok("game table changes invalidate the reusable Builder shape", D.competition_preview.call_count == 2)
        with tempfile.TemporaryDirectory(prefix="domestic-regions-") as folder:
            path = Path(folder, "regions.json")
            path.write_text(json.dumps({str(i): "North" if i <= 8 else "South" for i in range(1, 17)}), encoding="utf-8")
            with patch.object(D, "pick_file", return_value=str(path)):
                editor.load_regions.click()
        complete(editor, queued)
        ok("imported regions are stored with the draw and checked against opening entrants",
           len(editor.requests[ORIGINAL.code]["draw"]["regions"]) == 16 and metric(editor, 1) == "15")

        editor.mode.choices["groups"].setChecked(True)
        editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
        complete(editor, queued)
        ok("groups expose configuration, omit staggered entry and reuse planned counts",
           metric(editor, 1) == "31" and not editor.entry_controls
           and editor.flow.signature[0][0] == "Group stage")
        ok("valid group capacity is confirmed separately from the plan",
           "All selected clubs fit" in editor.group_status.text() and not editor.knockout_section.isHidden())
        editor.group_boxes["size"].setValue(3)
        ok("a group capacity shortfall reports how many clubs still need places",
           "4 clubs still need places" in editor.group_status.text() and editor.knockout_section.isHidden())
        editor.group_boxes["qualifiers"].setValue(4)
        ok("qualifiers above group size report the correction",
           "qualifiers per group to no more" in editor.group_status.text())
        editor.group_boxes["qualifiers"].setValue(2)
        editor.group_boxes["size"].setValue(5)
        complete(editor, queued)
        ok("infeasible group configuration exposes a planner diagnostic", "every selected club" in editor.summary.text())
        ok("invalid groups show actionable capacity guidance and hide the empty knockout section",
           "group places" in editor.group_status.text() and editor.knockout_section.isHidden()
           and ORIGINAL.code not in editor.summary.text())
        ok("invalid diagram explains the selected field and configured group capacity",
           "16 clubs selected, 20 places configured" in editor.flow.signature[0][1])
        before = deepcopy(app.project.recipe)
        page.apply_section(section)
        ok("Apply retains invalid drafts atomically", app.project.recipe == before and bool(editor.dirty_keys()))
        editor.group_boxes["size"].setValue(4)
        editor.check_plan()
        old_work, old_done = queued.pop(0)
        editor.group_boxes["legs"].setCurrentIndex(1)
        old_done(old_work(None))
        ok("late worker results are discarded after an edit", not editor._plans)
        complete(editor, queued)
        ok("double round robin refreshes planned match and date totals", metric(editor, 1) == "55")
        editor.tabs.setCurrentIndex(D.CALENDAR_TAB)
        editor.group_date_rows.cellWidget(0, 1).edit.setDate(D.CupDate.year.addDays(30))
        complete(editor, queued)
        ok("manual group dates use the same calendar plan and overview", "Manual dates" in editor.summary.text()
           and editor.requests[ORIGINAL.code]["group_dates"] == [30, None, None, None, None, None])
        if target := os.environ.get("DOMESTIC_SNAPSHOT"):
            editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
            qa.processEvents()
            assert page.grab().save(target)

        def fill_dialog(dialog):
            dialog.type_options["league"].click()
            dialog.name.setText("Fixture League Cup")
            assert dialog.buttons.button(QDialogButtonBox.Ok).isEnabled()
            return True

        with patch.object(D.AddCupDialog, "exec", fill_dialog):
            page.add_cup.click()
        added = editor._active.code
        ok("new cups have stable generated identities and are removable", page.remove_cup in page.more_button.menu().actions()
           and added.startswith("FL_ADV_") and added != ORIGINAL.code)
        lower = next(item for item in editor.division_controls if item[0] == LOWER)
        lower[1].setChecked(True)
        lower[2].setValue(6)
        editor.mode.choices["staggered"].setChecked(True)
        editor.entry_controls[LOWER.source].setCurrentIndex(1)
        editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
        complete(editor, queued)
        ok("Best Placed Teams uses a bounded numeric count and preserves the planner source", metric(editor, 0) == "22"
           and editor.requests[added]["divisions"][1] == {"added": "Primera B", "top": 6, "entry_round": 2}
           and "6 enter: Primera B" in editor.flow.signature[1][2:] and lower[2].number.maximum() == LOWER.clubs
           and lower[2].mode.currentText() == "Best Placed Teams")
        ok("entry round popup uses the seven-row vertical bound",
           editor.entry_controls[LOWER.source].maxVisibleItems() == 7)
        ok("participant capacity is visible and tracks selected divisions",
           "22 / 128 participants" in editor.participant_total.text() and "2 divisions" in editor.participant_total.text())
        editor.draw_choice.setCurrentIndex(editor.draw_choice.findData("shuffle"))
        editor.seed.setValue(42)
        editor.tabs.setCurrentIndex(D.CALENDAR_TAB)
        legs, venue, _extra, _pens, first, second = editor.round_controls[0]
        legs.setCurrentIndex(legs.findData(2))
        second = editor.round_controls[0][5]
        venue.setCurrentIndex(venue.findData("neutral"))
        ok("automatic dates disable individual reset actions", not first.reset.isEnabled() and not second.reset.isEnabled())
        first.edit.setDate(D.CupDate.year.addDays(8))
        second.edit.setDate(D.CupDate.year.addDays(10))
        complete(editor, queued)
        ok("rules, draw and manual dates reach planner validation", "preceding rounds or legs" in editor.summary.text()
           and editor.requests[added]["draw"]["seed"] == 42)
        editor.round_controls[0][5].edit.setDate(D.CupDate.year.addDays(11))
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        ok("switching competition and tabs preserves drafts", editor.requests[ORIGINAL.code]["group_stage"]["legs"] == 2
           and added in editor.requests)
        complete(editor, queued)
        page.apply_section(section)
        qa.processEvents()
        applied = deepcopy(app.project.recipe)
        ok("Apply preserves legacy cup fields and commits both advanced drafts as one Undo",
           len(applied["advanced_domestic_cups"]) == 2 and applied["game_cups"] == before["game_cups"]
           and app.project.undo() and "advanced_domestic_cups" not in app.project.recipe)
        qa.processEvents()
        ok("Redo restores both advanced cups", app.project.redo() and app.project.recipe == applied)
        qa.processEvents()
        editor = section["editor"]
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        editor.set_identity("name", "Copa Chile Revised")
        with patch.object(D, "ask", return_value=True):
            editor.opt_in.setChecked(False)
        editor.tree.setCurrentItem(editor.items[("advanced", added)])
        with patch.object(D, "ask", return_value=True):
            page.remove_cup.trigger()
        page.apply_section(section)
        qa.processEvents()
        ok("restore and remove clear only the advanced configurations", "advanced_domestic_cups" not in app.project.recipe
           and app.project.recipe["game_cups"] == before["game_cups"]
           and app.project.recipe["edits"]["competitions"]["56"] == {"name": "Copa Chile Revised"})
        page.close()

        platform.return_value = False
        app, page, editor = controls(False)
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        ok("FL26 displays compatibility guidance and keeps legacy creation enabled", page.add_cup.isEnabled()
           and not editor.opt_in.isEnabled() and "require FL27" in editor.summary.text())
        dialog = D.AddCupDialog(editor, editor.creation_catalog())
        ok("FL26 Add Cup offers legacy routes only and validates its default name",
           dialog.route.startswith("legacy:") and len(dialog.type_options) == 3
           and dialog.buttons.button(QDialogButtonBox.Ok).isEnabled())
        dialog.close()
        activate_cups(page, 1)
        field = editor.right.findChild(QLineEdit)
        field.setText("Edited legacy cup")
        ok("legacy competition remains editable in the Domestic detail on FL26", page.apply_button.isEnabled())
        source = next(key for choices in editor.creation_catalog().values() for kind, hosts in choices.items()
                      for key, _ in hosts if kind == "legacy:national")
        editor.create_legacy(source, "Fixture Legacy Cup")
        ok("legacy creation selects the new cup and stages its existing recipe fields",
           editor._active.key == source and editor._active.title == "Fixture Legacy Cup"
           and page.apply_button.isEnabled() and page.current_section() is page.sections[1])
        ok("pending legacy additions already occupy the National Cup role",
           "legacy:national" not in editor.creation_catalog()[editor._active.country])
        section = page.sections[1]
        awaiting = section["editor"].draft()
        page.owe(section, awaiting)
        editor.refresh_legacy(None)
        ok("a deferred new legacy draft remains discoverable before the old editor mounts",
           source in editor.items and editor.entries[source].title == "Fixture Legacy Cup")
        editor.select(editor.items[source], force=True)
        with patch.object(D, "ask", return_value=True):
            page.remove_cup.trigger()
        ok("removing an unapplied legacy cup removes its leaf and disables only that draft",
           source not in editor.items and not editor.legacy_cells(source)[1][0].isChecked())
        page.close()


def transitions():
    queued = []
    top, lower = replace(TOP, cid=55, tier=1), replace(LOWER, cid=370, tier=2)
    image = QPixmap(28, 20)
    image.fill()
    cache = Mock()
    cache.preview.return_value = image
    with ExitStack() as stack:
        for obj, name, kwargs in (
            (D, "domestic_catalog", {"return_value": ([lower, top], [ORIGINAL], {67: "Chile"})}),
            (D, "is_27", {"return_value": True}),
            (D.B, "game_leagues", {"return_value": GAME}),
            (D.B, "game_tops", {"return_value": []}),
            (D.league_artwork, "for_game", {"return_value": cache}),
            (D, "competition_preview", {"side_effect": preview}),
            (D, "run_job", {"side_effect": lambda work, done, failed: queued.append((work, done))}),
        ):
            stack.enter_context(patch.object(obj, name, **kwargs))
        app, page, editor = controls(True)
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        ok("original advanced tabs are disabled and explain how to enable them",
           all(not editor.tabs.isTabEnabled(i) and "Enable advanced" in editor.tabs.tabToolTip(i) for i in (1, 2, 3)))
        editor.opt_in.setChecked(True)
        editor.set_field("divisions", [{"original": 67}])
        complete(editor, queued)
        editor.tabs.setCurrentIndex(1)
        ok("division display order follows tier without changing the catalog order used for seeding",
           any(label.text() == top.name for label in editor.participants.itemAt(0).widget().findChildren(QLabel))
           and editor.division_controls[0][0] == lower)
        ok("division artwork is visible before the restore and re-enable sequence",
           all(not logo.pixmap().isNull() for logo in editor.division_logos))
        editor.change_mode("groups")
        ok("a new format does not show the old cached bracket while pending",
           not editor.flow.signature and metric(editor, 0) == "—")
        complete(editor, queued)
        editor.change_mode("staggered")
        complete(editor, queued)
        plan = editor._plans[ORIGINAL.code]
        ok("staggered with every cohort in round one adapts the plain bracket contract",
           "incoming" not in plan["knockout"]["rounds"][0] and plan["entry_arrivals"] == (16, 0, 0, 0)
           and "16 enter: Liga de Primera" in editor.flow.signature[0][2:])
        editor.check_plan()
        ok("identical verified staggered request reuses the checked result", not queued)
        with patch.object(D, "ask", return_value=False):
            editor.opt_in.setChecked(False)
        ok("cancel restores the checkbox and keeps the advanced draft", editor.opt_in.isChecked()
           and editor.requests[ORIGINAL.code]["divisions"] == [{"original": 67, "entry_round": 1}])
        editor.set_field("draw", {"method": "shuffle", "seed": 42})
        editor.check_plan()
        work, done = queued.pop()
        with patch.object(D, "ask", return_value=True):
            editor.opt_in.setChecked(False)
        editor.opt_in.setChecked(True)
        editor.tabs.setCurrentIndex(1)
        done(work(None))
        ok("pending obsolete result cannot replace the re-enabled draft or its logos",
           not editor._plans and not editor.flow.signature
           and all(not logo.pixmap().isNull() for logo in editor.division_logos))
        editor.set_field("divisions", [{"original": 67}])
        complete(editor, queued)
        editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
        legs = editor.round_controls[0][0]
        legs.setCurrentIndex(legs.findData(2))
        editor.tabs.setCurrentIndex(D.CALENDAR_TAB)
        first, second = editor.round_controls[0][-2:]
        first.edit.setDate(D.CupDate.year.addDays(8))
        second.edit.setDate(D.CupDate.year.addDays(11))
        ok("manual dates enable individual reset actions", first.reset.isEnabled() and second.reset.isEnabled())
        schedule = deepcopy(editor.requests[ORIGINAL.code]["round_dates"])
        editor.reset_rounds()
        complete(editor, queued)
        ok("resetting rules preserves saved return-leg dates and reports an actionable conflict",
           editor.requests[ORIGINAL.code]["round_dates"] == schedule
           and "saved return date with single-leg rules" in editor.summary.text()
           and not editor.date_rows.isColumnHidden(2)
           and "Conflict" in editor.date_rows.cellWidget(0, 2).currentWidget().text()
           and "Saved date conflict" in editor.date_rows.cellWidget(0, 2).currentWidget().toolTip())
        legs = editor.round_controls[0][0]
        legs.setCurrentIndex(legs.findData(2))
        rules = deepcopy(editor.requests[ORIGINAL.code]["round_rules"])
        editor.reset_dates()
        complete(editor, queued)
        ok("restoring automatic dates does not reset the round rules",
           editor.requests[ORIGINAL.code]["round_rules"] == rules
           and "round_dates" not in editor.requests[ORIGINAL.code])
        editor.set_field("draw", {"method": "shuffle", "seed": 7})
        editor.check_plan()
        work, done = queued.pop()
        page.retire_domestic()
        done(work(None))
        ok("retiring the editor drops a running result and prevents a replacement check",
           not editor._checking and not editor._timer.isActive() and not editor._plans)
        page.close()


def worker_shutdown():
    started, release = Event(), Event()

    def delayed(*args):
        started.set()
        assert release.wait(5), "Fixture worker did not receive its release signal"
        return preview(*args)

    with patch.object(D, "domestic_catalog", return_value=([TOP], [ORIGINAL], {67: "Chile"})), \
            patch.object(D, "is_27", return_value=True), patch.object(D.B, "game_leagues", return_value=GAME), \
            patch.object(D.B, "game_tops", return_value=[]), patch.object(D, "competition_preview", side_effect=delayed):
        _app, page, editor = controls(True)
        editor.tree.setCurrentItem(editor.items[ORIGINAL.key])
        editor.customize(True)
        assert ORIGINAL.code in editor.requests
        editor.check_plan()
        try:
            assert started.wait(5), "Fixture checker did not start"
            page.retire_domestic()
            page.close()
        finally:
            release.set()
        assert QThreadPool.globalInstance().waitForDone(5000), "Fixture Qt worker did not finish"
        qa.processEvents()
        ok("a real Qt worker finishes after close without publishing or restarting",
           not editor._checking and not editor._timer.isActive() and not editor._plans)


def initialization():
    top, lower = replace(TOP, tier=1), replace(LOWER, tier=2, parent=TOP.source)
    members = [(lower.source, [3, 4]), (top.source, [1, 2])]
    ok("a complete original field preserves cohort order",
       D.stock_divisions([1, 2, 3, 4], members) == (lower.source, top.source))
    ok("partial and ambiguous original fields require the documented fallback",
       not D.stock_divisions([1, 2, 3], members)
       and not D.stock_divisions([1, 2, 3, 4], [*members, (("original", 999), [1, 2])]))
    with patch.object(D, "domestic_catalog", return_value=([lower, top], [ORIGINAL], {67: "Chile"})), \
            patch.object(D.B, "game_tops", return_value=[]):
        _app, page, editor = controls(True)
        ok("unknown original field and a new National Cup use the highest tier",
           editor.original_start(ORIGINAL) == ((top.source,), False)
           and editor.new_sources("Chile", "national", lower.source) == [top.source])
        ok("a new League Cup starts with its host and linked eligible divisions",
           editor.new_sources("Chile", "league", top.source) == [top.source, lower.source])
        editor.project.recipe["leagues"].append({"name": "Primera B", "above": 67, "clubs": lower.clubs})
        with patch.object(D.B, "cup_takes_both", return_value=True):
            ok("an unambiguous full stock expansion retains the added division",
               editor.original_start(replace(ORIGINAL, stock_sources=(top.source,))) == ((top.source, lower.source), True))
        editor.project.recipe["leagues"][-1]["cup_field"] = 22
        ok("partial Classic expansion does not become a standings filter",
           editor.original_start(replace(ORIGINAL, stock_sources=(top.source,))) == ((top.source,), False))
        page.close()


def build_gate():
    advanced = {"advanced_domestic_cups": [{"kind": "league", "name": "Test", "code": "FL_ADV_TEST"}]}
    with patch.object(B.B, "FL27", False):
        try:
            B.B.plan(advanced, None)
        except B.B.BuildError as exc:
            ok("FL26 imported advanced recipe cannot plan", "FL 2027 only" in str(exc))
        else:
            raise AssertionError("advanced FL26 plan escaped its gate")
    with tempfile.TemporaryDirectory(prefix="domestic-platform-") as fake:
        # No executable is launched. The Build guard precedes file access.
        for fl27 in (False, True):
            with patch.object(B.B, "is_fl27", return_value=fl27):
                try:
                    B.B.build(advanced, None, fake)
                except B.B.BuildError as exc:
                    ok("edition-aware Build gate", ("planning only" if fl27 else "FL27 only") in str(exc))
                else:
                    raise AssertionError("advanced Build escaped its gate")


if __name__ == "__main__":
    run()
    transitions()
    worker_shutdown()
    initialization()
    build_gate()
    print("Domestic workspace checks passed")
