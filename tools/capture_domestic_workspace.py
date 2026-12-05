"""Capture the full Domestic workspace from disposable recipe data and read-only FL27 tables."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QThreadPool
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

import leaguebuilder as B
from modstudio.pages import domestic as D
from modstudio.pages import builder
from test_cups_page import qa


def settle(editor):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        qa.processEvents()
        if not (editor._checking or editor._timer.isActive()):
            qa.processEvents()
            return
        time.sleep(.01)
    raise RuntimeError("Domestic preview timed out")


def capture(window, output, dialog=None, *, popup=None, anchor=None):
    QTest.qWait(200)
    image = window.grab()
    origin = QPoint()
    if dialog:
        overlay = dialog.grab()
        painter = QPainter(image)
        origin = QPoint((image.width() - overlay.width()) // 2, (image.height() - overlay.height()) // 2)
        painter.drawPixmap(origin, overlay)
        painter.end()
    if popup:
        painter = QPainter(image)
        if anchor is None:
            position = window.mapFromGlobal(popup.mapToGlobal(QPoint()))
        else:
            position = origin + (dialog or window).mapFromGlobal(anchor.mapToGlobal(QPoint(0, anchor.height())))
        position.setX(max(0, min(position.x(), image.width() - popup.width())))
        position.setY(max(0, min(position.y(), image.height() - popup.height())))
        painter.drawPixmap(position, popup.grab())
        painter.end()
    if not image.save(str(output)):
        raise OSError(f"Could not save {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--imported-artwork", type=Path, help="A read-only club competition emblem to exercise retained world artwork")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="domestic-ui-snapshot-") as folder:
        settings = Path(folder, "settings.json")
        settings.write_text(json.dumps({"check_updates": False, "lang": "en", "page": "Settings"}), encoding="utf-8")
        missing = "source/imported/cup-emblem.png"
        retained = {missing: [args.imported_artwork.name]} if args.imported_artwork else {}
        art_dir = str(args.imported_artwork.resolve().parent) if args.imported_artwork else folder
        if args.imported_artwork and not args.imported_artwork.is_file():
            raise OSError(f"Missing representative artwork {args.imported_artwork}")
        with patch.dict(os.environ, {"APPDATA": folder, "FL26_DIR": ""}), \
                patch.object(builder, "world_dir", return_value=art_dir), \
                patch.object(builder, "world_copies", return_value=retained):
            from modstudio import app as A
            with patch.object(A, "APPDIR", folder), patch.object(A, "SETTINGS", str(settings)), \
                    patch.object(A, "guess_folders", return_value=[]), patch.object(A.Main, "update_running"), \
                    patch.object(D, "is_27", return_value=True), patch.object(builder, "is_27", return_value=True):
                window = A.Main()
                B.FL27 = True
                B.CLUBS_MIN = B.CLUBS_MIN_FL27
                B.W.set_cid_wide(True)
                project = window.project
                project.base = args.tables
                project.path = None
                project.countries = B.country_names(args.tables)
                project.confeds = B.country_confederations(args.tables)
                source = {"original": 67}
                project.recipe = dict(world="Domestic UI fixture", leagues=[
                    dict(name="Primera B", country="Chile", above="67", clubs=12, legs=2,
                         **({"logo": missing} if retained else {})),
                    dict(name="Fiji Premier League", country="Fiji", clubs=8, legs=2, cup=True, supercup=True,
                         **({"cup_logo": missing} if retained else {})),
                    dict(name="New Zealand National League", country="New Zealand", clubs=8, legs=2, cup=True),
                ], advanced_domestic_cups=[dict(kind="national", code="CHILE_D1_CUP", original={"cid": 56, "reg": 68},
                                                 format="knockout", divisions=[source])])
                project._forget()
                window.resize(1440, 900)
                window.show()
                window.open_page("Cups")
                page = window.page("Cups")
                editor = page.domestic_section["editor"]
                assert ("original", 70) not in editor.items, "Stock English promotion playoff must be excluded"
                editor.tree.setCurrentItem(editor.items[("original", 56)])
                editor.tree.scrollToItem(editor.items[("original", 56)])
                settle(editor)
                assert "Valid offline plan" in editor.validation_status.text(), editor.summary.text()
                for index in range(editor.tabs.count()):
                    editor.tabs.setCurrentIndex(index)
                    assert editor.overview.isVisible() and editor.search.isVisible()
                    title = editor.tabs.tabText(index).lower().replace("&&", "and").replace(" ", "-")
                    if title == "participants" and retained:
                        assert any(not label.pixmap().isNull() for label in editor.division_logos)
                    capture(window, args.output / f"{index + 1:02}-{title}.png")
                window.resize(1600, 1000)
                editor.tabs.setCurrentIndex(0)
                scroll = editor.tabs.currentWidget().verticalScrollBar()
                scroll.setValue(scroll.maximum())
                capture(window, args.output / "setup-format-and-draw.png")
                editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
                capture(window, args.output / "diagram-flexible.png")
                editor.default_rules.legs.setCurrentIndex(editor.default_rules.legs.findData(2))
                editor.apply_defaults.click()
                capture(window, args.output / "automatic-checking-and-default-rules.png")
                settle(editor)
                capture(window, args.output / "bulk-two-legged-verified.png")
                editor.reset_rounds()
                settle(editor)
                legs = editor.round_controls[0][0].legs
                legs.setCurrentIndex(legs.findData(2))
                settle(editor)
                capture(window, args.output / "rounds-two-legs.png")
                editor.tabs.setCurrentIndex(D.CALENDAR_TAB)
                assert not editor.date_rows.isColumnHidden(2)
                planned = editor._plans[editor._active.code]["automatic_round_dates"][0][0]
                editor.round_controls[0][-2].edit.setDate(D.CupDate.year.addDays(planned % 365))
                settle(editor)
                assert editor.calendar_facts[0].text() == "Mixed"
                capture(window, args.output / "calendar-mixed-legs.png")
                return_day = editor._plans[editor._active.code]["automatic_round_dates"][0][1]
                editor.round_controls[0][-1].edit.setDate(D.CupDate.year.addDays(return_day % 365))
                editor.reset_rounds()
                settle(editor)
                assert not editor.date_rows.isColumnHidden(2)
                capture(window, args.output / "calendar-saved-return-conflict.png")
                editor.reset_dates()
                settle(editor)
                window.resize(1920, 1080)
                for mode in ("staggered", "groups"):
                    editor.tabs.setCurrentIndex(0)
                    editor.mode.choices[mode].setChecked(True)
                    if mode == "staggered":
                        editor.set_field("divisions", [dict(source, entry_round=1),
                                                       {"added": "Primera B", "top": 6, "entry_round": 2}])
                        editor.select(editor.tree.currentItem(), force=True)
                    else:
                        editor.set_field("divisions", [source])
                        editor.select(editor.tree.currentItem(), force=True)
                    editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
                    settle(editor)
                    assert "Valid offline plan" in editor.validation_status.text(), editor.summary.text()
                    capture(window, args.output / f"diagram-{mode}.png")
                    if mode == "staggered":
                        editor.tabs.setCurrentIndex(1)
                        picker = editor.entry_controls[("added", "Primera B")]
                        picker.showPopup()
                        QTest.qWait(150)
                        assert picker.view().verticalScrollBar().maximum() > 0
                        capture(window, args.output / "entry-round-popup.png", popup=picker.view().window(), anchor=picker)
                        picker.hidePopup()
                        capture(window, args.output / "participants-staggered.png")
                window.resize(1280, 800)
                editor.tabs.setCurrentIndex(D.CALENDAR_TAB)
                qa.processEvents()
                assert editor.overview.isVisible() and all(editor.splitter.sizes())
                capture(window, args.output / "desktop-1280-calendar.png")
                window.resize(1440, 900)
                editor.tabs.setCurrentIndex(D.ROUNDS_TAB)
                editor.group_boxes["size"].setValue(5)
                settle(editor)
                assert "16 clubs selected, 20 places configured" in editor.summary.text(), editor.summary.text()
                capture(window, args.output / "invalid-groups.png")
                editor.group_boxes["size"].setValue(4)
                settle(editor)
                dialog = D.AddCupDialog(editor, editor.creation_catalog())
                show_dialog(window, dialog, args.output, args.imported_artwork)
                verify_fa_transitions(page, window, args.output, args.imported_artwork)
                editor.tree.setCurrentItem(editor.items[("original", 56)])
                if not editor.opt_in.currentData():
                    with patch.object(D.DomesticEditor, "confirm_format_switch", return_value=True):
                        editor.opt_in.setCurrentIndex(editor.opt_in.findData(True))
                editor.mode.choices["flexible"].setChecked(True)
                editor.tabs.setCurrentIndex(0)
                for method in ("seeded", "shuffle", "regional"):
                    editor.draw_choice.choices[method].setChecked(True)
                    qa.processEvents()
                    editor.tabs.currentWidget().ensureWidgetVisible(editor.draw_choice)
                    capture(window, args.output / f"draw-{method}.png")
                editor.tree.setCurrentItem(editor.items[("ours", "Fiji Premier League", 0)])
                menu = page.more_button.menu()
                assert all("remove" not in action.text().lower() for action in menu.actions())
                menu.popup(page.more_button.mapToGlobal(QPoint(0, page.more_button.height())))
                capture(window, args.output / "domestic-more.png", popup=menu, anchor=page.more_button)
                menu.hide()
                from modstudio.pages.remove_cups import RemoveCupsDialog
                removal = RemoveCupsDialog(editor)
                removal.show()
                fiji = removal.league_rows[("ours", "Fiji Premier League", 0)]
                key = ("ours", "Fiji Premier League", 1)
                if key in removal.league_rows:
                    fiji.setCheckState(0, D.Qt.Checked)
                    capture(window, args.output / "remove-cups-partial.png", removal)
                removal.select_visible.click()
                capture(window, args.output / "remove-cups-all.png", removal)
                removal.search.setText("Fiji")
                capture(window, args.output / "remove-cups-filtered.png", removal)
                removal.show_review()
                capture(window, args.output / "remove-cups-review.png", removal)
                removal.close()
                page.discard_section(page.domestic_section)
                editor = page.domestic_section["editor"]
                classic = editor.items[("ours", "Fiji Premier League", 0)]
                editor.tree.setCurrentItem(classic)
                editor.tree.scrollToItem(classic)
                assert not editor.metrics.isVisible() and not editor.diagram_title.isVisible()
                assert editor.opt_in.isEnabled() and editor.opt_in.currentData() is False
                if retained:
                    assert not classic.icon(0).isNull() and not editor.original_logo.view.pixmap().isNull()
                capture(window, args.output / "classic-cup.png")
                if retained:
                    verify_artwork_transaction(page, project, folder)
                    assert project.undo()
                    QTest.qWait(50)
                capture_management(window, page, project, args.output)
                window.close()
                assert QThreadPool.globalInstance().waitForDone(5000), "Fixture Qt workers did not finish"
                qa.processEvents()


def capture_management(window, page, project, output):
    editor = page.domestic_section["editor"]
    key = ("ours", "Fiji Premier League", 0)
    editor.tree.setCurrentItem(editor.items[key])
    def inspect_confirmation(dialog, expected_mode, filename, accepted):
        assert editor.opt_in.currentData() is expected_mode
        dialog.show()
        capture(window, output / filename, dialog)
        return accepted

    with patch.object(D.FormatSwitchDialog, "exec", lambda dialog: inspect_confirmation(
            dialog, False, "switch-to-advanced.png", 1)):
        editor.opt_in.setCurrentIndex(editor.opt_in.findData(True))
    settle(editor)
    assert editor._active.key == key and editor.opt_in.currentData()
    capture(window, output / "classic-owner-advanced-planning.png")
    with patch.object(D.FormatSwitchDialog, "exec", lambda dialog: inspect_confirmation(
            dialog, True, "restore-classic.png", 0)):
        editor.opt_in.setCurrentIndex(editor.opt_in.findData(False))
    page.apply_button.click()
    QTest.qWait(80)
    editor = page.domestic_section["editor"]
    league = project.recipe["leagues"][1]
    league_dialog = builder.LeagueDialog(window, project, league)
    league_dialog.navigation.setCurrentRow(league_dialog.CUPS)
    league_dialog.fit()
    league_dialog.show()
    capture(window, output / "league-editor-domestic-relationships.png", league_dialog)
    league_dialog.close()
    empty_league = {"name": "No Cup Fixture", "country": "Fiji", "clubs": 8, "legs": 2}
    project.recipe["leagues"].append(empty_league)
    no_cups = builder.LeagueDialog(window, project, empty_league)
    no_cups.navigation.setCurrentRow(no_cups.CUPS)
    no_cups.fit()
    no_cups.show()
    capture(window, output / "league-editor-no-cups.png", no_cups)
    no_cups.close()
    second = {"name": "Fixture Second Division", "above": league["name"], "clubs": 8}
    third = {"name": "Fixture Third Division", "above": second["name"], "clubs": 8, "cup_join": True}
    project.recipe["leagues"].extend((second, third))
    before = league.get("europe")
    league["europe"] = [[1, 14], [0, 14]]
    review = D.RemoveCupsDialog(editor)
    review.selected.add(key)
    review.show_review()
    assert review.reviewed and review.reviewed[2], review.effects_note.text()
    review.show()
    capture(window, output / "review-automatic-dependency-and-access.png", review)
    league["cinematics"] = {"cup": "Fixture"}
    review.show_review()
    assert not review.confirm.isEnabled()
    capture(window, output / "review-protected-reference.png", review)
    league.pop("cinematics")
    if before is None:
        league.pop("europe")
    else:
        league["europe"] = before
    review.close()
    league.update(clubs=14, season="calendar",
                  apertura={"playoff": 8, "playoff_format": "groups", "grand_final": True},
                  calendar_days={"cup": [65, 107, 149, 191, 233, 275, 317], "supercup": [27]})
    project.recipe["advanced_domestic_cups"] = []
    retained = builder.LeagueDialog(window, project, league)
    retained.navigation.setCurrentRow(retained.CUPS)
    retained.fit()
    retained.show()
    capture(window, output / "league-editor-retained-classic.png", retained)
    retained.close()
    second["country"] = third["country"] = league["country"]
    lower = builder.LeagueDialog(window, project, third)
    lower.navigation.setCurrentRow(lower.CUPS)
    lower.fit()
    lower.show()
    capture(window, output / "league-editor-lower-division-entry.png", lower)
    lower.close()
    countries = project.countries[:18]
    project.recipe["leagues"] += [dict(name=f"Review League {i + 1}", country=countries[i % len(countries)],
                                       clubs=12, legs=2, league_cup=True) for i in range(60)]
    project.changed.emit()
    QTest.qWait(130)
    editor = page.domestic_section["editor"]
    review = D.RemoveCupsDialog(editor)
    review.select_visible.click()
    review.show_review()
    assert len(review.selected) >= 60
    review.show()
    capture(window, output / "review-large-removal.png", review)
    review.close()


def show_dialog(window, dialog, output, artwork):
    assert dialog.country.currentData() == "Chile"
    assert not dialog.type_options["national"].isEnabled()
    dialog.show()
    dialog.raise_()
    if artwork:
        art = QPixmap(str(artwork))
        cache = D.league_artwork.LeagueArtwork()
        cache.images.update({division.cid: art for division in dialog.host_divisions if division and division.cid})
        with patch.object(D.league_artwork, "for_game", return_value=cache):
            dialog.refresh_host_artwork()
            assert not dialog.host.itemIcon(0).isNull() and not dialog.host.itemIcon(1).isNull()
    capture(window, output / "add-cup.png", dialog)
    dialog.host.showPopup()
    capture(window, output / "associated-division-popup.png", dialog,
            popup=dialog.host.view().window(), anchor=dialog.host)
    dialog.host.hidePopup()
    assert dialog.format_mode.count() == 2
    dialog.format_mode.setCurrentIndex(dialog.format_mode.findData("legacy:league"))
    capture(window, output / "add-cup-classic-route.png", dialog)
    dialog.country.setCurrentText("Argentina")
    assert not dialog.type_options["national"].isEnabled() and not dialog.type_options["super"].isEnabled()
    capture(window, output / "add-cup-occupied-roles.png", dialog)
    dialog.close()


def verify_fa_transitions(page, window, output, artwork):
    editor = page.domestic_section["editor"]
    fa_cup = editor.items[("original", 15)]
    editor.tree.setCurrentItem(fa_cup)
    editor.tree.scrollToItem(fa_cup)
    assert editor._active.code == "ENGLAND_D1_CUP"
    assert all(not editor.tabs.isTabEnabled(i) for i in (1, 2, 3))
    capture(window, output / "original-basics-disabled.png")
    cache = D.league_artwork.LeagueArtwork()
    if artwork:
        for division in editor.divisions:
            if division.country == "England" and division.cid:
                cache.images[division.cid] = QPixmap(str(artwork))
    with patch.object(D.league_artwork, "for_game", return_value=cache), patch.object(D.DomesticEditor, "confirm_format_switch", return_value=True):
        editor.opt_in.setCurrentIndex(editor.opt_in.findData(True))
        editor.tabs.setCurrentIndex(1)
        settle(editor)
        assert metric_value(editor, 0) == "44"
        assert all(checked.isChecked() for _division, checked, _selection in editor.division_controls)
        capture(window, output / "fa-cup-initial-participants.png")
        if artwork:
            assert all(not logo.pixmap().isNull() for logo in editor.division_logos)
        editor.opt_in.setCurrentIndex(editor.opt_in.findData(False))
        editor.opt_in.setCurrentIndex(editor.opt_in.findData(True))
        editor.tabs.setCurrentIndex(1)
        settle(editor)
        if artwork:
            assert all(not logo.pixmap().isNull() for logo in editor.division_logos)
        row_names = [editor.participants.itemAt(i).widget().findChild(QLabel, "cardtitle").text()
                     for i in range(editor.participants.count())]
        assert row_names[0:2] == ["Premier League", "EFL Championship"], row_names
        capture(window, output / "participants-after-restore.png")
        editor.opt_in.setCurrentIndex(editor.opt_in.findData(False))


def metric_value(editor, index):
    return editor.metrics.cards[index].value.text()


def verify_artwork_transaction(page, project, folder):
    key = ("ours", "Fiji Premier League", 0)

    def selected(has_logo):
        QTest.qWait(20)
        editor = page.domestic_section["editor"]
        editor.tree.setCurrentItem(editor.items[key])
        QTest.qWait(20)
        assert editor.items[key].icon(0).isNull() != has_logo
        assert editor.original_logo.view.pixmap().isNull() != has_logo
        return editor

    selected(True).original_logo.clear()
    selected(False)
    page.discard_section(page.current_section())
    selected(True).original_logo.clear()
    project.path = str(Path(folder, "disposable-recipe.json"))
    page.apply_section(page.current_section())
    selected(False)
    assert project.undo()
    selected(True)
    assert project.redo()
    selected(False)


if __name__ == "__main__":
    main()
