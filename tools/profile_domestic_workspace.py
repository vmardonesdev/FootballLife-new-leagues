"""Read-only Domestic benchmark, using real Builder and disposable world metadata."""

import argparse
from collections import defaultdict
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
from statistics import median
import time
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QThreadPool, QTimer, Qt

import lbplayers
import leaguebuilder as B
from modstudio.pages import domestic as D
from modstudio.ui import run_job
from test_cups_page import App, Cups, qa


def fixture(base):
    leagues = []
    for i, country in enumerate(B.country_names(base)[:60]):
        for tier in range(3):
            name = f"Profile {i:02d}/{tier + 1}"
            league = dict(name=name, country=country, clubs=8, legs=2)
            if tier:
                league["above"] = leagues[-1]["name"]
            else:
                league["cup"] = True
            leagues.append(league)
    players = {f"{league['name']}/{club}": {"edits": {
        str(slot): {"name": f"Profile Player {slot:02d}"} for slot in range(18)}}
        for league in leagues for club in range(league["clubs"])}
    cup = dict(kind="national", code="CHILE_D1_CUP", original={"cid": 56, "reg": 68},
               format="knockout", divisions=[{"original": 67}])
    return dict(world="DomesticProfile", leagues=leagues, players=players, advanced_domestic_cups=[cup])


def stats(values):
    ordered = sorted(values)
    return dict(n=len(ordered), median=round(median(ordered), 2),
                p95=round(ordered[max(0, math.ceil(.95 * len(ordered)) - 1)], 2), max=round(ordered[-1], 2)) if ordered else {"n": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", required=True)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--bulk-removal", action="store_true")
    parser.add_argument("--bulk-artwork", type=Path, help="Use one representative read-only crest in the removal fixture")
    args = parser.parse_args()
    B.FL27 = True
    B.CLUBS_MIN = B.CLUBS_MIN_FL27
    B.W.set_cid_wide(True)
    base = Path(args.tables)
    data = fixture(base)
    app = App()
    app.project.base = str(base)
    app.project.countries = B.country_names(base)
    app.project.confeds = B.country_confederations(base)
    app.project.recipe = data
    app.project._forget()
    metrics, ticks, active = defaultdict(list), defaultdict(list), defaultdict(list)
    jobs = []
    phase, last = "idle", time.perf_counter()
    navigation_step = "selection"

    def pulse():
        nonlocal last
        now = time.perf_counter()
        elapsed = (now - last) * 1000
        ticks[phase].append(elapsed)
        if phase == "navigation":
            ticks[f"navigation:{navigation_step}"].append(elapsed)
        active[phase].append(QThreadPool.globalInstance().activeThreadCount())
        last = now

    def wait(seconds):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            qa.processEvents()
            time.sleep(.001)

    def instrument(owner, method, changes=None):
        work = getattr(owner, method)

        def measured(*a, **k):
            start = time.perf_counter()
            prior = getattr(a[0], changes, None) if changes else None
            try:
                return work(*a, **k)
            finally:
                elapsed = (time.perf_counter() - start) * 1000
                metrics[method].append(elapsed)
                if changes and getattr(a[0], changes, None) is not prior:
                    metrics[changes + "_rebuild"].append(elapsed)

        return patch.object(owner, method, measured)

    def track(name, work):
        submitted = phase

        def timed(progress):
            start = time.perf_counter()
            try:
                return work(progress)
            finally:
                jobs.append((submitted, name, start, time.perf_counter()))

        return timed

    with ExitStack() as stack:
        stack.enter_context(patch.object(D, "is_27", return_value=True))
        stack.enter_context(patch.object(D, "run_job", side_effect=lambda work, *args:
                                         run_job(track("checker", work), *args)))
        for owner, method, changes in ((B, "plan", None), (lbplayers, "check", None),
                                       (D.DomesticEditor, "check_plan", None),
                                       (D.DomesticEditor, "fill_rounds", "round_controls"),
                                       (D.DomesticEditor, "fill_tree", None), (D.DomesticEditor, "mount_advanced", None)):
            stack.enter_context(instrument(owner, method, changes))
        if hasattr(D, "CupFlow"):
            stack.enter_context(instrument(D.CupFlow, "render", "signature"))
        page = app.cups = Cups(app)
        page.resize(1440, 900)
        page.show()
        page.shown()
        editor = page.domestic_section["editor"]
        orig = editor.items[("original", 56)]
        editor.tree.setCurrentItem(orig)
        timer = QTimer(timerType=Qt.PreciseTimer, interval=5, timeout=pulse)
        timer.start()

        def settle():
            until = time.monotonic() + 15
            while (editor._checking or editor._timer.isActive()) and time.monotonic() < until:
                wait(.025)
            if editor._checking or editor._timer.isActive():
                raise RuntimeError("Timed out waiting for the Domestic checker")

        phase = "initial"
        settle()
        if not editor._plans.get("CHILE_D1_CUP", {}).get("calendar_budget"):
            raise RuntimeError(editor._diagnostic or "The synthetic world did not produce a plan")
        phase = "idle"
        wait(.3)
        phase = "navigation"
        others = [item for key, item in editor.items.items() if key[0] == "original" and key != ("original", 56)][:3]
        for outer in range(3):
            navigation_step = "selection"
            editor.tree.setCurrentItem(others[outer])
            wait(.03)
            editor.tree.setCurrentItem(orig)
            wait(.02)
            navigation_step = "tabs"
            for tab in range(editor.tabs.count()):
                editor.tabs.setCurrentIndex(tab)
                wait(.02)
        phase = "repeat_tabs"
        for _ in range(3):
            for tab in range(editor.tabs.count()):
                editor.tabs.setCurrentIndex(tab)
                wait(.02)
        phase = "participant_edits"
        top = editor.division_controls[0][2]
        for i in range(12):
            top.setValue(12 + i % 2)
            wait(.035)
        top.setValue(0)
        settle()
        phase = "burst"
        for seed in range(16):
            editor.set_field("draw", {"method": "shuffle", "seed": seed})
            wait(.035)
        settle()
        phase = "paced"
        for seed in range(16, 20):
            editor.set_field("draw", {"method": "shuffle", "seed": seed})
            wait(.6)
        settle()
        phase = "equivalent"
        for _ in range(3):
            editor.check_plan()
            settle()
            wait(.025)
        phase = "contended"
        competing = []
        run_job(track("competing", lambda _p: [lbplayers.check(data) for _ in range(3)]), competing.append)
        editor.set_field("draw", {"method": "shuffle", "seed": 22})
        editor.check_plan()
        settle()
        until = time.monotonic() + 10
        while not competing and time.monotonic() < until:
            wait(.02)
        bulk = None
        if args.bulk_removal:
            phase = "bulk_removal"
            bulk = {}
            def measure(label, operation):
                started = time.perf_counter()
                value = operation()
                bulk[label] = round((time.perf_counter() - started) * 1000, 2)
                wait(.03)
                return value
            from modstudio.pages.remove_cups import RemoveCupsDialog
            builder_runs = len(metrics["plan"])
            if args.bulk_artwork:
                from PySide6.QtGui import QIcon
                def load_artwork():
                    for key, item in editor.items.items():
                        if editor.is_removable(editor.entries[key]):
                            item.setIcon(0, QIcon(editor.artwork(str(args.bulk_artwork), 0, 48, None)))
                measure("sample_artwork_ms", load_artwork)
            dialog = measure("dialog_and_cached_artwork_ms", lambda: RemoveCupsDialog(editor))
            measure("select_all_ms", dialog.select_visible.click)
            measure("filter_ms", lambda: dialog.search.setText("Profile 01"))
            bulk["selected_cups"] = len(dialog.selected)
            bulk["cached_logos"] = sum(not item.icon(0).isNull() for item in dialog.league_rows.values())
            measure("dependency_review_ms", dialog.show_review)
            assert dialog.confirm.isEnabled()
            dialog.close()
            measure("stage_ms", lambda: editor.stage_removals(dialog.selected, bulk=True))
            bulk["builder_runs_during_staging"] = len(metrics["plan"]) - builder_runs
            measure("apply_ms", page.apply_button.click)
            bulk["applied_cups"] = sum(not league.get("cup") for league in app.project.recipe["leagues"]
                                      if not league.get("above"))
            bulk["builder_runs_during_removal"] = len(metrics["plan"]) - builder_runs
        timer.stop()
        job_times = defaultdict(list)
        for stage, name, start, stop in jobs:
            job_times[f"{stage}:{name}"].append((stop - start) * 1000)
        overlap = sum(max(0, min(a_end, b_end) - max(a_start, b_start)) * 1000
                      for _, a, a_start, a_end in jobs for _, b, b_start, b_end in jobs if a == "checker" and b == "competing")
        result = dict(leagues=len(data["leagues"]), player_edits=sum(len(p["edits"]) for p in data["players"].values()),
                      tick_ms={k: stats(v) | {"over_20": sum(t >= 20 for t in v)} for k, v in ticks.items()},
                      peak_workers={k: max(v) for k, v in active.items()},
                      calls_ms={k: stats(v) for k, v in metrics.items()},
                      jobs_ms={k: stats(v) for k, v in job_times.items()}, competing_overlap_ms=round(overlap, 2))
        if bulk is not None:
            result["bulk_removal"] = bulk
        print(json.dumps(result, indent=2))
        if args.json:
            args.json.write_text(json.dumps(result, indent=2), encoding="utf-8")
        page.close()


if __name__ == "__main__":
    main()
