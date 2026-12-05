"""Capture the full Domestic workspace from disposable recipe data and read-only FL27 tables."""

import argparse
import json
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPainter

import leaguebuilder as B
from modstudio.pages import domestic as D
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


def capture(window, output, dialog=None):
    qa.processEvents()
    image = window.grab()
    if dialog:
        overlay = dialog.grab()
        painter = QPainter(image)
        painter.drawPixmap((image.width() - overlay.width()) // 2, (image.height() - overlay.height()) // 2, overlay)
        painter.end()
    if not image.save(str(output)):
        raise OSError(f"Could not save {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="domestic-ui-snapshot-") as folder:
        settings = Path(folder, "settings.json")
        settings.write_text(json.dumps({"check_updates": False, "lang": "en", "page": "Settings"}), encoding="utf-8")
        with patch.dict(os.environ, {"APPDATA": folder, "FL26_DIR": ""}):
            from modstudio import app as A
            with patch.object(A, "APPDIR", folder), patch.object(A, "SETTINGS", str(settings)), \
                    patch.object(A, "guess_folders", return_value=[]), patch.object(D, "is_27", return_value=True):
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
                    dict(name="Primera B", country="Chile", above="67", clubs=12, legs=2),
                    dict(name="Fiji Premier League", country="Fiji", clubs=8, legs=2, cup=True),
                    dict(name="New Zealand National League", country="New Zealand", clubs=8, legs=2, cup=True),
                ], advanced_domestic_cups=[dict(kind="national", code="CHILE_D1_CUP", original={"cid": 56, "reg": 68},
                                                 format="knockout", divisions=[source])])
                project._forget()
                window.resize(1440, 900)
                window.show()
                window.open_page("Cups")
                page = window.page("Cups")
                editor = page.domestic_section["editor"]
                editor.tree.setCurrentItem(editor.items[("original", 56)])
                editor.tree.scrollToItem(editor.items[("original", 56)])
                settle(editor)
                assert "Verified offline" in editor.summary.text(), editor.summary.text()
                for index in range(editor.tabs.count()):
                    editor.tabs.setCurrentIndex(index)
                    assert editor.overview.isVisible() and editor.search.isVisible()
                    title = editor.tabs.tabText(index).lower()
                    capture(window, args.output / f"{index + 1:02}-{title}.png")
                window.resize(1600, 1000)
                editor.tabs.setCurrentIndex(3)
                capture(window, args.output / "diagram-flexible.png")
                window.resize(1920, 1080)
                for mode in ("staggered", "groups"):
                    editor.tabs.setCurrentIndex(1)
                    editor.mode.choices[mode].setChecked(True)
                    if mode == "staggered":
                        editor.set_field("divisions", [dict(source, entry_round=1),
                                                       {"added": "Primera B", "top": 6, "entry_round": 2}])
                        editor.select(editor.tree.currentItem(), force=True)
                    else:
                        editor.set_field("divisions", [source])
                        editor.select(editor.tree.currentItem(), force=True)
                    editor.tabs.setCurrentIndex(3)
                    settle(editor)
                    assert "Verified offline" in editor.summary.text(), editor.summary.text()
                    capture(window, args.output / f"diagram-{mode}.png")
                window.resize(1280, 800)
                editor.tabs.setCurrentIndex(6)
                qa.processEvents()
                assert editor.overview.isVisible() and all(editor.splitter.sizes())
                capture(window, args.output / "desktop-1280-calendar.png")
                window.resize(1440, 900)
                editor.tabs.setCurrentIndex(3)
                editor.group_boxes["size"].setValue(5)
                settle(editor)
                assert "16 clubs selected, 20 places configured" in editor.summary.text(), editor.summary.text()
                capture(window, args.output / "invalid-groups.png")
                editor.group_boxes["size"].setValue(4)
                settle(editor)
                dialog = D.AddCupDialog(editor, editor.creation_catalog())
                show_dialog(window, dialog, args.output)
                page.discard_section(page.domestic_section)
                window.close()


def show_dialog(window, dialog, output):
    assert dialog.country.currentData() == "Chile"
    assert not dialog.kind.model().item(dialog.kind.findData("national")).isEnabled()
    dialog.show()
    dialog.raise_()
    capture(window, output / "add-cup.png", dialog)
    dialog.close()
    return 0


if __name__ == "__main__":
    main()
