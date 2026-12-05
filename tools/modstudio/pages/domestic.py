"""Domestic competition workspace. Legacy forms retain their existing field patches."""
from copy import deepcopy
from dataclasses import dataclass, replace
import json

from PySide6.QtCore import QSignalBlocker, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QHeaderView, QInputDialog, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSpinBox, QSplitter,
                               QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)
from shiboken6 import isValid

import leaguebuilder as B
from domestic_calendar import Capacity, Season, cup_calendar, schedule_cups
from domestic_rules import draw_clubs, draw_settings, round_dates, round_rules
from .. import gamecrest, league_artwork
from ..editor_containers import SectionTabs
from ..i18n import _
from ..pickers import country_text, search_text
from ..project import is_27
from ..ui import ask, hint, pick_file, row, run_job
from .builder import PictureField, pixmap
from .cup_editors import CupConflict, GameCupsEditor, OurCupsEditor


CONTINENTS = {2: "Europe", 3: "Asia", 4: "South America", 5: "Oceania", 6: "North America", 7: "Africa"}
FORMATS = (("flexible", "Flexible Knockout"), ("staggered", "Staggered Knockout"), ("groups", "Groups + Knockout"))
PENDING = "Advanced formats are for planning only. Live validation is pending and Build is blocked."
FL26 = "Advanced domestic formats require FL27. Original and legacy cups are available in FL26."


@dataclass(frozen=True)
class Division:
    source: tuple
    name: str
    country: str
    conf: int
    season: str = ""


@dataclass(frozen=True)
class Competition:
    key: tuple
    title: str
    country: str
    conf: int
    cid: int = 0
    reg: int = 0
    code: str = ""
    can_customize: bool = False
    logo: str | None = None


def domestic_catalog(project):
    """Projected browse metadata. The Builder remains the authority on eligibility."""
    recipe, base = project.recipe, project.base
    divisions, competitions = [], []
    game_countries = {}
    if base:
        try:
            comp, regs = (B.M.load(base, name) for name in ("Competition.bin", "CompetitionRegulation.bin"))
            regrow = {B.u16(regs, i + B.M.R_ID): regs[i:i + B.M.REG] for i in range(0, len(regs), B.M.REG)}
            records = {B.M.comp_cid(comp, i): comp[i:i + B.M.COMP] for i in range(0, len(comp), B.M.COMP)}
            regions = {key: B.M.dec_region(value[B.M.REGION_OFF]) for key, value in records.items()}
            leagues = B.game_leagues(base)
            game_countries = B.game_league_countries(base, leagues)
            by_region = {}
            top_regions = set()
            for reg, cid, name, _clubs in leagues:
                r = regrow[reg]
                if not 0 < reg < 1024 or not B.M.get_tier(r) or B.fl26world.fmt(r) in B.fl26world.F_SEASON_HALVES:
                    continue
                country = game_countries.get(reg, "")
                conf = project.confeds.get(country, records[cid][B.M.FLAG_OFF] & 15)
                by_region.setdefault(regions[cid], (country, conf))
                if B.M.get_tier(r) == 1:
                    top_regions.add(regions[cid])
                season = "calendar" if regions[cid] in B.CALENDAR_REGIONS and country not in B.august_countries(recipe) else ""
                divisions.append(Division(("original", reg), name, country, conf, season))
            by_cid = {}
            for reg, r in sorted(regrow.items()):
                cid = B.M.reg_cid(r)
                region = regions.get(cid)
                if not 0 < reg < 1024 or r[B.M.R_TYPE] != 3 or region not in by_region:
                    continue
                code = B.M.code_of(records[cid])
                title = B.text(r[B.M.R_NAME:B.M.R_NAME + B.M.NAME_SLOT])
                country, conf = by_region[region]
                supported = (region in top_regions and code.endswith("_CUP")
                             and B.home_cup(regrow, regions, region) == reg)
                if cid not in by_cid or supported:
                    by_cid[cid] = Competition(("original", cid), title or code, country, conf, cid, reg, code, supported)
            competitions = list(by_cid.values())
        except (OSError, ValueError, KeyError, SystemExit):
            pass  # Missing/incomplete tables still allow editing legacy recipe rows.
    added = {l.get("name"): l for l in recipe.get("leagues") or () if l.get("name")}
    native_countries = {key: d.country for d in divisions for key in (d.name, str(d.source[1]))}
    for name, league in added.items():
        if league.get("exhibition") or league.get("others") or not league.get("name"):
            continue
        parent, seen = league, {name}
        country = parent.get("country") or ""
        while not country and parent.get("above"):
            above = str(parent["above"])
            if above in seen:
                break
            seen.add(above)
            parent = added.get(above, {})
            country = parent.get("country") or native_countries.get(above, "")
        divisions.append(Division(("added", name), name, country,
                                  project.confeds.get(country, 0), league.get("season", "")))
    return divisions, competitions, game_countries


def advanced_requests(recipe):
    values = recipe.get("advanced_domestic_cups") or ()
    return {item["code"]: deepcopy(item) for item in values
            if isinstance(item, dict) and isinstance(item.get("code"), str)}


def competition_preview(recipe, base):
    return {cup["code"]: cup for cup in B.plan(recipe, base).get("advanced_domestic_cups", ())}


class DomesticEditor(QWidget):
    changed = Signal()
    requires_tables = False

    @staticmethod
    def refresh_inputs(project):
        return (project.recipe.get("advanced_domestic_cups"), is_27(getattr(project.app, "game", None)),
                (project.recipe.get("edits") or {}).get("competitions"),
                [(l.get("name"), l.get("country"), l.get("above"), l.get("clubs"))
                 for l in project.recipe.get("leagues") or ()])

    def __init__(self, parent, project, *, page, draft=None):
        super().__init__(parent)
        self.page, self.project = page, project
        self.base = project.base
        self.fl27 = is_27(getattr(project.app, "game", None))
        self.baseline = advanced_requests(project.recipe)
        self.requests = deepcopy(self.baseline)
        self.identity_base = deepcopy((project.recipe.get("edits") or {}).get("competitions") or {})
        self.identities = deepcopy(self.identity_base)
        self.divisions, self.originals, self.game_countries = domestic_catalog(project)
        self._active = None
        self.active_legacy = None
        self._view = None
        self._loading = False
        self._version = 0
        self._checking = False
        self._checked = None
        self._plans = {}
        self._diagnostic = ""
        self._flags = {}
        self._game_tops = ()
        if self.base:
            try:
                self._game_tops = B.game_tops(self.base)
            except (OSError, ValueError, SystemExit):
                pass
        self._legacy = list(self.legacy_rows())
        self._timer = QTimer(self, singleShot=True, interval=500, timeout=self.check_plan)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        layout.addWidget(self.splitter, 1)
        left = QWidget()
        nav = QVBoxLayout(left)
        nav.setContentsMargins(0, 0, 8, 0)
        self.search = QLineEdit(placeholderText=_("Find a competition or country..."))
        self.search.textChanged.connect(self.filter_tree)
        nav.addWidget(self.search)
        self.tree = QTreeWidget(headerHidden=True, rootIsDecorated=True, uniformRowHeights=True)
        self.tree.setIconSize(QSize(22, 20))
        self.tree.currentItemChanged.connect(self.select)
        nav.addWidget(self.tree, 1)
        self.add = QPushButton(_("Add competition"))
        self.add.clicked.connect(self.add_competition)
        self.remove = QPushButton(_("Remove competition"))
        self.remove.clicked.connect(self.remove_competition)
        nav.addWidget(row(self.add, self.remove))
        self.add.setEnabled(self.fl27 and any(d.country for d in self.divisions))
        if not self.fl27:
            self.add.setToolTip(_(FL26))
        self.splitter.addWidget(left)
        self.right = QWidget()
        self.detail = QVBoxLayout(self.right)
        self.detail.setContentsMargins(10, 0, 0, 0)
        self.splitter.addWidget(self.right)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([285, 700])
        self.entries = {}
        self.items = {}
        self.rows = self.entries
        self.fill_tree()
        if self.requests and self.fl27:
            self._timer.start()

    def legacy_rows(self):
        # Build only the lightweight catalog on opening. The established editor
        # and its widgets are materialized when the first legacy leaf is selected.
        have = {str(r["league"]): r for r in GameCupsEditor.refresh_inputs(self.project) if "league" in r}
        for rid, name, has_super in self._game_tops:
            country = self.game_countries.get(rid, "")
            conf = self.project.confeds.get(country, 0)
            recipe = have.get(str(rid), {})
            yield Competition(("game", rid, 0), recipe.get("name") or name + " " + _("League Cup"), country, conf,
                              logo=recipe.get("logo"))
            if not has_super:
                yield Competition(("game", rid, 1), recipe.get("super_name") or name + " " + _("Super Cup"), country, conf,
                                  logo=recipe.get("super_logo"))
        for league in OurCupsEditor.refresh_inputs(self.project):
            name, country = league["name"], league["country"]
            for index, (label, field) in enumerate((("National Cup", "cup"), ("Super Cup", "supercup"),
                                                       ("League Cup", "league_cup"))):
                yield Competition(("ours", name, index), league.get(field + "_name") or f"{name} {_(label)}",
                                  country, self.project.confeds.get(country, 0), logo=league.get(field + "_logo"))

    def refresh_legacy(self, section):
        fresh = list(self.legacy_rows())
        if {c.key for c in fresh} != {c.key for c in self._legacy}:
            self._legacy = fresh
            self.fill_tree()
            return
        self._legacy = fresh
        for entry in fresh:
            self.entries[entry.key] = entry
            item = self.items[entry.key]
            item.setText(0, entry.title)
            if not entry.logo:
                item.setIcon(0, QIcon())
        self.update_artwork()
        self.filter_tree(self.search.text())
        if self.active_legacy is section:
            self.select(self.tree.currentItem())

    def fill_tree(self, key=None):
        key = key or (self._active.key if self._active else None)
        added = []
        for code, settings in self.requests.items():
            if "original" in settings and any(c.code == code for c in self.originals):
                continue
            sources = settings.get("divisions") or []
            first = next((d for d in self.divisions if sources and sources[0].get(d.source[0]) == d.source[1]), None)
            added.append(Competition(("advanced", code), settings.get("name", code), first.country if first else "",
                                     first.conf if first else 0, code=code, logo=settings.get("logo")))
        originals = [replace(c, title=self.identities.get(str(c.cid), {}).get("name") or c.title,
                             logo=self.identities.get(str(c.cid), {}).get("logo")) for c in self.originals]
        leaves = [*originals, *self._legacy, *added]
        self.entries.clear()
        self.items.clear()
        with QSignalBlocker(self.tree):
            self.tree.clear()
            branches, countries = {}, {}
            for entry in sorted(leaves, key=lambda x: (CONTINENTS.get(x.conf, "Other"), x.country, x.title.casefold())):
                if entry.conf not in branches:
                    branches[entry.conf] = QTreeWidgetItem(self.tree, [_(CONTINENTS.get(entry.conf, "Other"))])
                group = (entry.conf, entry.country)
                if group not in countries:
                    countries[group] = QTreeWidgetItem(branches[entry.conf], [_(entry.country or "Country unavailable")])
                item = QTreeWidgetItem(countries[group], [entry.title])
                item.setData(0, Qt.UserRole, entry.key)
                item.setToolTip(0, entry.code or entry.title)
                self.entries[entry.key], self.items[entry.key] = entry, item
            self.tree.expandAll()
            item = self.items.get(key) or next(iter(self.items.values()), None)
            self.tree.setCurrentItem(item)
        self.country_items = countries
        self.filter_tree(self.search.text())
        self.request_artwork()
        self.select(self.tree.currentItem())

    def request_artwork(self):
        game = getattr(self.project.app, "game", None)
        cache = league_artwork.for_game(game)
        if cache:
            cache.request(game, {c.cid for c in self.entries.values() if c.cid}, self, self.update_artwork)
        self.update_artwork()
        if self._flags or not getattr(game, "folder", "") or getattr(self, "_flag_loading", False):
            return
        self._flag_loading = True
        countries = {name: 0 for _conf, name in self.country_items if name}

        def ready(images):
            if not isValid(self):
                return
            self._flag_loading = False
            for name, data in images.items():
                icon = QPixmap()
                if icon.loadFromData(data):
                    self._flags[name] = QIcon(icon)
            self.update_artwork()

        run_job(lambda _p: gamecrest.country_flags(game, self.base, countries), ready, lambda _t: ready({}))

    def update_artwork(self):
        cache = league_artwork.for_game(getattr(self.project.app, "game", None))
        for (_conf, name), item in self.country_items.items():
            item.setIcon(0, self._flags.get(name, QIcon()))
        for key, entry in self.entries.items():
            art = pixmap(entry.logo, 22) if entry.logo else (cache.preview(entry.cid, 22) if cache else None)
            if art is not None and not art.isNull():
                self.items[key].setIcon(0, QIcon(art))
        logo = getattr(self, "original_logo", None)
        if logo is not None and not logo.path and self._active and cache:
            art = cache.preview(self._active.cid, 40)
            if art is not None:
                logo.view.setPixmap(art)

    def filter_tree(self, text):
        needle = search_text(text)
        for key, entry in self.entries.items():
            self.items[key].setHidden(bool(needle) and needle not in search_text(f"{entry.title} {entry.code}")
                                      and needle not in country_text(entry.country))
        for item in self.country_items.values():
            item.setHidden(all(item.child(i).isHidden() for i in range(item.childCount())))
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setHidden(all(item.child(j).isHidden() for j in range(item.childCount())))

    def select(self, item, _previous=None):
        previous = getattr(self, "tabs", None)
        tab = previous.currentIndex() if previous and isValid(previous) else 0
        self._active = self.entries.get(item.data(0, Qt.UserRole) if item else None)
        self.active_legacy = None
        while self.detail.count():
            widget = self.detail.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.summary = None
        self.tabs = None
        self.original_logo = None
        entry = self._active
        self.remove.setEnabled(bool(entry and entry.key[0] == "advanced" and not self.requests[entry.code].get("original")))
        if entry is None:
            self.detail.addWidget(hint(_("Select a competition")))
        elif entry.key[0] in ("game", "ours"):
            self.mount_legacy(entry)
        else:
            self.mount_advanced(entry, tab)
        self.page.domestic_selection_changed()

    def mount_legacy(self, entry):
        source, key, index = entry.key
        section = self.page.sections[source == "ours"]
        self.active_legacy = section
        editor = section["editor"]
        self.detail.addWidget(QLabel(entry.title))
        if editor is None or key not in editor.keys():
            self.detail.addWidget(hint(_("This competition's legacy settings are unavailable.")))
            return
        position = editor.keys().index(key)
        values = editor.rows[position]
        cells = values[1][index * 3:index * 3 + 3] if source == "ours" else values[1 + index * 3:4 + index * 3]
        holder = QWidget()
        form = QFormLayout(holder)
        toggle = QCheckBox(_("Enabled"), checked=cells[0].isChecked())
        name = QLineEdit(cells[1].text(), placeholderText=cells[1].placeholderText())
        logo = PictureField(cells[2].path, 40, compact=True, project=self.project)
        for label, widget, original in zip(("Competition", "Name", "Logo"), (toggle, name, logo), cells):
            form.addRow(_(label), widget)
            widget.setEnabled(original.isEnabled())
            widget.setToolTip(original.toolTip())
        toggle.toggled.connect(cells[0].setChecked)
        name.textChanged.connect(cells[1].setText)

        def logo_changed():
            cells[2].path = logo.path
            cells[2].show_it()
            cells[2].changed()

        logo.changed = logo_changed
        self.detail.addWidget(holder, 1)

    def view_state(self):
        return {"search": self.search.text(), "entry": self._active.key if self._active else None,
                "tab": self.tabs.currentIndex() if self.tabs else 0, "sizes": self.splitter.sizes()}

    def restore_view(self, view):
        if view.get("entry") in self.items:
            self.tree.setCurrentItem(self.items[view["entry"]])
        self.search.setText(view.get("search", ""))
        if self.tabs:
            self.tabs.setCurrentIndex(view.get("tab", 0))
        if view.get("sizes") and all(view["sizes"]):
            self.splitter.setSizes(view["sizes"])

    def dirty_keys(self):
        return self.changed_requests() | {("identity", cid) for cid in self.changed_identities()}

    def changed_requests(self):
        return {code for code in self.baseline.keys() | self.requests.keys()
                if self.baseline.get(code) != self.requests.get(code)}

    def changed_identities(self):
        return {cid for cid in self.identity_base.keys() | self.identities.keys()
                if self.identity_base.get(cid) != self.identities.get(cid)}

    def draft(self):
        return {"view": self.view_state(), "base": self.base, "baseline": deepcopy(self.baseline),
                "requests": deepcopy(self.requests), "identity_base": deepcopy(self.identity_base),
                "identities": deepcopy(self.identities)}

    def restore_draft(self, draft):
        self.base, self.baseline = draft["base"], deepcopy(draft["baseline"])
        self.requests = deepcopy(draft["requests"])
        self.identity_base, self.identities = deepcopy(draft["identity_base"]), deepcopy(draft["identities"])
        self.fill_tree(draft["view"].get("entry"))
        self.restore_view(draft["view"])
        self.edited()

    def reconcile(self):
        self.fl27 = is_27(getattr(self.project.app, "game", None))
        view = self.view_state()
        self.divisions, self.originals, self.game_countries = domestic_catalog(self.project)
        self.add.setEnabled(self.fl27 and any(d.country for d in self.divisions))
        self._legacy = list(self.legacy_rows())
        self.fill_tree(view.get("entry"))
        self.restore_view(view)
        self.edited()

    def proposed(self, recipe):
        values = recipe.get("advanced_domestic_cups") or []
        pending = {code: self.requests.get(code) for code in self.changed_requests()}
        current = advanced_requests(recipe)
        for code, value in pending.items():
            if current.get(code) not in (self.baseline.get(code), value):
                raise CupConflict(_("Competition settings changed elsewhere. Your draft is kept; Discard reloads the current project."))
        result = [pending.get(item.get("code"), item) if isinstance(item, dict) else item for item in values]
        result.extend(pending[c] for c in self.requests if c in pending and c not in current)
        return [item for item in result if item is not None]

    def check_plan(self):
        if self._checking or not self.fl27 or not self.project.base:
            return
        recipe, base, version = self.project.recipe, self.project.base, self._version
        try:
            proposed = self.proposed(recipe)
        except CupConflict as exc:
            self._diagnostic = str(exc)
            self.update_summary()
            return
        self._checking = True
        generation = getattr(self.project, "_gen", None)
        draft = dict(recipe, advanced_domestic_cups=deepcopy(proposed))
        self.update_summary()

        def done(result):
            if not isValid(self):
                return
            self._checking = False
            if (recipe is not self.project.recipe or base != self.project.base or version != self._version
                    or generation != getattr(self.project, "_gen", None)):
                self._timer.start()
                return
            self._checked = (version, generation, result)
            self._plans, self._diagnostic = result
            if self.tabs and self._active and self._active.code in self._plans:
                self.fill_rounds()
            self.update_summary()
            self.changed.emit()

        def check(_progress):
            round_fields = ("round_rules", "round_dates", "group_dates")
            for request in draft["advanced_domestic_cups"]:
                for field in round_fields:
                    request.pop(field, None)
            try:
                plans = competition_preview(draft, base) if proposed else {}
            except (B.BuildError, ValueError, OSError) as exc:
                return {}, str(exc)
            for request in proposed:
                plan = plans[request["code"]]
                plan.update({k: request[k] for k in round_fields if k in request})
                try:
                    scope = dict(plan)
                    scope.pop("draw", None)  # drawing requires the current edition's club evidence
                    settings = request.get("draw") or {}
                    sources = request["divisions"]
                    if settings.get("method") == "regional":
                        if not settings.get("regions"):
                            raise ValueError(_("Load a club-region map to validate this regional draw."))
                        if all("original" in d and "top" not in d for d in sources):
                            native = {reg: sorted(clubs) for reg, _cid, _name, clubs in B.game_leagues(base)}
                            cohort = [(native[d["original"]], d.get("entry_round", 1)) for d in sources]
                            draw_clubs([c for clubs, _ in cohort for c in clubs],
                                       [stage for clubs, stage in cohort for _ in clubs], plan["knockout"], settings)
                    first = request["divisions"][0]
                    division = next((d for d in self.divisions if first.get(d.source[0]) == d.source[1]), None)
                    model = cup_calendar(scope, Season(2027, not division or division.season != "calendar"),
                                         range(1, plan["participant_count"] + 1))
                    # Check the cup's own dates only. Live availability is not known.
                    schedule_cups([model], [], Capacity(max(e.matches for e in model.events), model.matches,
                                                        model.fixtures, model.dates, model.kinds))
                    plan["calendar_budget"] = (model.matches, len(model.events))
                except ValueError as exc:
                    plan["diagnostic"] = str(exc)
            return plans, ""

        run_job(check, done, lambda trace: done(({}, trace.strip().splitlines()[-1])))

    def apply(self, recipe):
        dirty = self.dirty_keys()
        if not dirty:
            return False
        if self.base != self.project.base:
            raise CupConflict(_("The game tables changed. Your draft is kept; Discard to reload the current project."))
        proposed = self.proposed(recipe)
        if any(code in self.requests for code in self.changed_requests()):
            if not is_27(getattr(self.project.app, "game", None)):
                raise CupConflict(_(FL26))
            if not self._checked or self._checked[:2] != (self._version, getattr(self.project, "_gen", None)):
                self.check_plan()
                raise CupConflict(_("Check the current plan before applying. Your draft is kept."))
            diagnostics = [p["diagnostic"] for p in self._plans.values() if "diagnostic" in p]
            if self._diagnostic or diagnostics:
                raise CupConflict(self._diagnostic or "\n".join(diagnostics))
        identity = dict((recipe.get("edits") or {}).get("competitions") or {})
        for cid in self.changed_identities():
            if not any(str(c.cid) == cid for c in self.originals):
                raise CupConflict(_("This competition is not in the selected game's tables. Your draft is kept."))
            current = dict(identity.get(cid, {}))
            for field in ("name", "logo"):
                old = self.identity_base.get(cid, {}).get(field)
                new = self.identities.get(cid, {}).get(field)
                if old == new:
                    continue
                if current.get(field) not in (old, new):
                    raise CupConflict(_("Competition settings changed elsewhere. Your draft is kept; Discard reloads the current project."))
                if new:
                    current[field] = new
                else:
                    current.pop(field, None)
            if current:
                identity[cid] = current
            else:
                identity.pop(cid, None)
        if self.changed_requests():
            if proposed:
                recipe["advanced_domestic_cups"] = proposed
            else:
                recipe.pop("advanced_domestic_cups", None)
        if self.changed_identities():
            edits = dict(recipe.get("edits") or {})
            if identity:
                edits["competitions"] = identity
            else:
                edits.pop("competitions", None)
            if edits:
                recipe["edits"] = edits
            else:
                recipe.pop("edits", None)
        return True

    def edited(self):
        self._version += 1
        self._plans, self._diagnostic = {}, ""
        if self.fl27:
            self._timer.start()
        self.update_summary()
        self.changed.emit()

    def eligible(self, entry):
        request = self.requests.get(entry.code, {})
        chosen = {(k, v) for source in request.get("divisions", ()) for k, v in source.items() if k in ("original", "added")}
        return [d for d in self.divisions if (entry.country and d.country == entry.country) or d.source in chosen]

    def add_competition(self):
        if not self.fl27 or not self.divisions:
            return
        choices = sorted({d.country for d in self.divisions if d.country})
        if not choices:
            return
        country, ok = QInputDialog.getItem(self, _("Add competition"), _("Country"), choices,
                                           choices.index(self._active.country) if self._active and self._active.country in choices else 0,
                                           False)
        if not ok:
            return
        kinds = [_('National Cup'), _('League Cup')]
        kind, ok = QInputDialog.getItem(self, _("Add competition"), _("Competition type"), kinds, 0, False)
        if not ok:
            return
        name, ok = QInputDialog.getText(self, _("Add competition"), _("Name"))
        if ok and name.strip():
            self.create_competition(country, "national" if kind == kinds[0] else "league", name.strip())

    def create_competition(self, country, kind, name):
        division = next((d for d in self.divisions if d.country == country), None)
        if not self.fl27 or not division or kind not in ("national", "league") or not name.strip():
            return
        stem = "".join(B.ascii_letters(name).upper().split())[:16] or "CUP"
        stem = "FL_ADV_" + ("".join(c for c in stem if c.isascii() and c.isalnum()) or "CUP")
        codes = self.requests.keys() | {entry.code for entry in self.originals}
        code, suffix = stem, 1
        while code in codes:
            suffix += 1
            code = f"{stem[:22]}_{suffix}"
        self.requests[code] = {"name": name, "code": code, "kind": kind, "format": "knockout",
                               "divisions": [dict([division.source])]}
        self.fill_tree(("advanced", code))
        self.edited()

    def remove_competition(self):
        entry = self._active
        if not entry or entry.key[0] != "advanced" or self.requests[entry.code].get("original"):
            return
        if ask(self, _("Remove competition"), _("Remove %s from this world?") % entry.title):
            del self.requests[entry.code]
            self.fill_tree()
            self.edited()

    def customize(self, enabled):
        entry = self._active
        if enabled and self.fl27 and entry.can_customize:
            divisions = self.eligible(entry)
            self.requests[entry.code] = {"kind": "national", "code": entry.code, "format": "knockout",
                                        "original": {"cid": entry.cid, "reg": entry.reg},
                                        "divisions": [dict([divisions[0].source])] if divisions else []}
        elif not enabled and self.requests.get(entry.code, {}).get("original"):
            self.requests.pop(entry.code)
        self.select(self.tree.currentItem())
        self.edited()

    def mount_advanced(self, entry, tab):
        request = self.requests.get(entry.code, {})
        original = entry.key[0] == "original" or bool(request.get("original"))
        self.summary = hint("")
        self.summary.setWordWrap(True)
        self.detail.addWidget(self.summary)
        self.tabs = SectionTabs()
        self.tabs.tabBar().setUsesScrollButtons(True)
        self.detail.addWidget(self.tabs, 1)
        forms = []
        for title in ("General", "Format", "Participants", "Structure", "Rules", "Draw", "Calendar"):
            body = QWidget()
            form = QFormLayout(body)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            scroll = QScrollArea(widgetResizable=True)
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setWidget(body)
            self.tabs.addTab(scroll, _(title))
            forms.append(form)
        general, format_form, participants, structure, rules, draw, calendar = forms
        native = entry.key[0] == "original"
        name = QLineEdit(request.get("name", entry.title))
        name.setReadOnly(not native and (original or not self.fl27))
        name.textEdited.connect(lambda value: self.set_identity("name", value) if native else self.set_field("name", value))
        general.addRow(_("Name"), name)
        logo = PictureField(entry.logo if native else request.get("logo"), 40, compact=True, project=self.project)
        logo.setEnabled(native or (not original and self.fl27))
        logo.changed = lambda: self.set_identity("logo", logo.path) if native else self.set_field("logo", logo.path)
        if native and not logo.path:
            icon = self.items[entry.key].icon(0).pixmap(40, 40)
            logo.view.setPixmap(icon)
            self.original_logo = logo
        general.addRow(_("Logo"), logo)
        identity = request.get("original") or {"cid": entry.cid, "reg": entry.reg}
        general.addRow(_("Competition identity"), QLabel(f"{entry.code} · {identity['cid']} / {identity['reg']}"
                      if identity["reg"] else f"{entry.code} · {_('ID assigned by Builder')}"))
        if original:
            self.opt_in = QCheckBox(_("Customize original format"), checked=bool(request))
            self.opt_in.setEnabled(bool(request) or (self.fl27 and entry.can_customize))
            self.opt_in.toggled.connect(self.customize)
            general.addRow(self.opt_in)
        self.check = QPushButton(_("Check plan"))
        self.check.clicked.connect(self.check_plan)
        self.check.setEnabled(bool(request and self.fl27 and self.project.base))
        general.addRow(self.check)
        for i in range(1, len(forms)):
            self.tabs.setTabEnabled(i, bool(request and self.fl27))
        if not request or not self.fl27:
            self.update_summary()
            return

        mode = "groups" if request.get("format") == "groups_knockout" else (
            "staggered" if any("entry_round" in d for d in request.get("divisions", ())) else "flexible")
        self.mode = QComboBox()
        for key, label in FORMATS:
            self.mode.addItem(_(label), key)
        self.mode.setCurrentIndex(self.mode.findData(mode))
        self.mode.currentIndexChanged.connect(lambda _i: self.change_mode(self.mode.currentData()))
        format_form.addRow(_("Format"), self.mode)
        self.participants = QTableWidget(0, 3)
        self.participants.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.participants.setHorizontalHeaderLabels([_("Select"), _("Division"), _("Selection")])
        self.participants.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.participants.verticalHeader().hide()
        participants.addRow(self.participants)
        self.entry_rows = QTableWidget(0, 2)
        self.entry_rows.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.entry_rows.setHorizontalHeaderLabels([_("Division"), _("Entry round")])
        self.entry_rows.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.entry_rows.verticalHeader().hide()
        if mode == "staggered":
            structure.addRow(self.entry_rows)
        if mode == "groups":
            self.group_boxes = {}
            for key, label, lo, hi in (("groups", "Groups", 1, 8), ("size", "Group size", 2, 8),
                                      ("qualifiers", "Qualifiers per group", 1, 8), ("legs", "Group meetings", 1, 2)):
                spin = QSpinBox(minimum=lo, maximum=hi, value=request["group_stage"][key])
                self.group_boxes[key] = spin
                structure.addRow(_(label), spin)
                spin.valueChanged.connect(lambda _v: self.set_field(
                    "group_stage", {k: w.value() for k, w in self.group_boxes.items()}))
        self.shape_rows = self.table(("Round", "Ties", "Byes", "Legs"))
        self.rule_rows = self.table(("Round", "Venue and home order", "Extra time", "Penalties"))
        self.date_rows = self.table(("Round", "First date", "Return date"))
        self.group_date_rows = self.table(("Group matchday", "Date")) if mode == "groups" else None
        structure.addRow(self.shape_rows)
        rules.addRow(self.rule_rows)
        calendar.addRow(hint(_("Automatic dates are the default. Manual dates use the game's day of year, from 0 to 364.")))
        if self.group_date_rows is not None:
            calendar.addRow(self.group_date_rows)
        calendar.addRow(self.date_rows)
        reset = QPushButton(_("Reset round rules and dates"))
        reset.clicked.connect(self.reset_rounds)
        calendar.addRow(reset)
        if mode != "groups":
            settings = request.get("draw") or {"method": "seeded"}
            self.draw_choice = QComboBox()
            self.draw_choice.addItem(_("Seeded"), "seeded")
            self.draw_choice.addItem(_("Deterministic shuffle"), "shuffle")
            self.draw_choice.addItem(_("Regional opening"), "regional")
            self.draw_choice.setCurrentIndex(self.draw_choice.findData(settings["method"]))
            self.seed = QSpinBox(minimum=-2147483648, maximum=2147483647, value=settings.get("seed", 0))
            self.seed.setEnabled(settings["method"] == "shuffle")
            self.draw_choice.currentIndexChanged.connect(self.draw_changed)
            self.seed.valueChanged.connect(self.draw_changed)
            draw.addRow(_("Draw"), self.draw_choice)
            draw.addRow(_("Shuffle seed"), self.seed)
            self.load_regions = QPushButton(_("Load club regions..."))
            self.load_regions.clicked.connect(self.import_regions)
            self.load_regions.setEnabled(settings["method"] == "regional")
            self.region_note = hint("")
            self.region_note.setWordWrap(True)
            draw.addRow(self.load_regions)
            draw.addRow(self.region_note)
            self.show_regions(settings)
        else:
            draw.addRow(hint(_("Groups use deterministic division order. Knockout seeds follow group finishing positions.")))
        self.fill_participants()
        self.fill_rounds()
        self.tabs.setCurrentIndex(tab)
        self.update_summary()

    @staticmethod
    def table(headers):
        table = QTableWidget(0, len(headers))
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setHorizontalHeaderLabels([_(header) for header in headers])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        return table

    def set_field(self, name, value):
        if self._loading or not self.fl27:
            return
        entry = self._active
        request = self.requests.get(entry.code)
        if request is None:
            return
        if value is None:
            request.pop(name, None)
        else:
            request[name] = value
        if name in ("name", "logo") and entry.key in self.items:
            title = request.get("name") or entry.code
            self.entries[entry.key] = self._active = replace(entry, title=title, logo=request.get("logo"))
            self.items[entry.key].setText(0, title)
            if name == "logo":
                art = pixmap(value, 22)
                self.items[entry.key].setIcon(0, QIcon(art) if art is not None else QIcon())
        self.edited()

    def set_identity(self, field, value):
        entry = self._active
        original = next(c for c in self.originals if c.cid == entry.cid)
        cid = str(original.cid)
        existing = dict(self.identities.get(cid, {}))
        value = value.strip() if value else None
        if value and not (field == "name" and value == original.title):
            existing[field] = value
        else:
            existing.pop(field, None)
        if existing:
            self.identities[cid] = existing
        else:
            self.identities.pop(cid, None)
        self.entries[entry.key] = self._active = replace(entry, title=existing.get("name") or original.title,
                                                        logo=existing.get("logo"))
        self.items[entry.key].setText(0, self._active.title)
        self.items[entry.key].setIcon(0, QIcon())
        self.update_artwork()
        self.changed.emit()

    def change_mode(self, mode):
        request = self.requests[self._active.code]
        request["format"] = "groups_knockout" if mode == "groups" else "knockout"
        if mode == "groups":
            request.setdefault("group_stage", {"groups": 4, "size": 4, "legs": 1, "qualifiers": 2})
            request.pop("draw", None)
        else:
            request.pop("group_stage", None)
            request.pop("group_dates", None)
        for division in request.get("divisions", ()):
            if mode == "staggered":
                division.setdefault("entry_round", 1)
            else:
                division.pop("entry_round", None)
        self.edited()
        self.select(self.tree.currentItem())

    def fill_participants(self):
        request = self.requests[self._active.code]
        selected = {(k, value): source for source in request.get("divisions", ())
                    for k, value in source.items() if k in ("original", "added")}
        self.division_controls = []
        eligible = self.eligible(self._active)
        known = {d.source for d in eligible}
        eligible += [Division(key, _("Unavailable division: %s") % key[1], "", 0)
                     for key in selected if key not in known]
        self.participants.setRowCount(len(eligible))
        for index, division in enumerate(eligible):
            source = selected.get(division.source)
            checked = QCheckBox(checked=bool(source))
            top = QSpinBox(minimum=0, maximum=128, value=(source or {}).get("top", 0))
            top.setSpecialValueText(_("All Teams"))
            top.setPrefix(_("Top") + " ")
            top.setEnabled(checked.isChecked())
            self.participants.setCellWidget(index, 0, checked)
            self.participants.setItem(index, 1, QTableWidgetItem(division.name))
            self.participants.setCellWidget(index, 2, top)
            checked.toggled.connect(top.setEnabled)
            checked.toggled.connect(self.participants_changed)
            top.valueChanged.connect(self.participants_changed)
            self.division_controls.append((division, checked, top))
        self.fill_entries()

    def participants_changed(self, *_):
        request = self.requests[self._active.code]
        previous = {(k, value): source for source in request.get("divisions", ())
                    for k, value in source.items() if k in ("original", "added")}
        active = {d.source: (d, top.value()) for d, check, top in self.division_controls if check.isChecked()}
        order = [*previous, *(key for key in active if key not in previous)]
        result = []
        for key in order:
            if key not in active:
                continue
            source = dict([key])
            limit = active[key][1]
            if limit:
                source["top"] = limit
            if self.mode.currentData() == "staggered":
                source["entry_round"] = previous.get(key, {}).get("entry_round", 1)
            result.append(source)
        self.set_field("divisions", result)
        self.fill_entries()

    def fill_entries(self):
        request = self.requests[self._active.code]
        selected = request.get("divisions", [])
        self.entry_rows.setRowCount(0)
        if self.mode.currentData() != "staggered":
            return
        self.entry_rows.setRowCount(len(selected))
        for i, source in enumerate(selected):
            division = next((d for d in self.divisions if source.get(d.source[0]) == d.source[1]), None)
            self.entry_rows.setItem(i, 0, QTableWidgetItem(division.name if division else _("Unavailable division")))
            spin = QSpinBox(minimum=1, maximum=8, value=source.get("entry_round", 1))
            spin.valueChanged.connect(lambda value, src=source: (src.update(entry_round=value), self.edited()))
            self.entry_rows.setCellWidget(i, 1, spin)

    def fill_rounds(self):
        entry = self._active
        request = self.requests.get(entry.code, {})
        plan = self._plans.get(entry.code, {})
        bracket = (plan.get("knockout") or (plan.get("groups_plan") or {}).get("knockout") or {}).get("rounds", [])
        count = len(bracket)
        if not count:
            return
        try:
            rules = round_rules(request.get("round_rules"), count)
            dates = round_dates(request["round_dates"], rules) if "round_dates" in request else [None] * count
        except ValueError:
            rules, dates = round_rules(None, count), [None] * count
        self._loading = True
        self.round_controls = []
        if self.group_date_rows is not None:
            group_days = (plan.get("groups_plan") or {}).get("group_matchdays", 0)
            self.group_date_rows.setRowCount(0)
            self.group_date_rows.setRowCount(group_days)
            saved = request.get("group_dates", [])
            for i in range(group_days):
                self.group_date_rows.setItem(i, 0, QTableWidgetItem(str(i + 1)))
                spin = QSpinBox(minimum=-1, maximum=364)
                spin.setSpecialValueText(_("Automatic"))
                spin.setValue(saved[i] if i < len(saved) and saved[i] is not None else -1)
                spin.valueChanged.connect(self.group_days_changed)
                self.group_date_rows.setCellWidget(i, 1, spin)
        for table in (self.shape_rows, self.rule_rows, self.date_rows):
            table.setRowCount(0)
            table.setRowCount(count)
        for i, (stage, rule, manual) in enumerate(zip(bracket, rules, dates)):
            for table in (self.shape_rows, self.rule_rows, self.date_rows):
                table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.shape_rows.setItem(i, 1, QTableWidgetItem(str(len(stage["ties"]))))
            self.shape_rows.setItem(i, 2, QTableWidgetItem(str(stage['byes'])))
            legs = QSpinBox(minimum=1, maximum=2, value=rule["legs"])
            self.shape_rows.setCellWidget(i, 3, legs)
            venue = QComboBox()
            for key, label in (("home_away", "First seed at home"), ("away_home", "Second seed at home"), ("neutral", "Neutral venue")):
                venue.addItem(_(label), key)
            venue.setCurrentIndex(venue.findData(rule["venue"]))
            extra = QCheckBox(checked=rule["extra_time"])
            pens = QCheckBox(checked=rule["penalties"])
            for col, widget in enumerate((venue, extra, pens), 1):
                self.rule_rows.setCellWidget(i, col, widget)
            first, second = [QSpinBox(minimum=-1, maximum=364) for _ in range(2)]
            for col, spin in enumerate((first, second), 1):
                spin.setSpecialValueText(_("Automatic"))
                day = manual[col - 1] if manual and col <= len(manual) else None
                spin.setValue(-1 if day is None else day)
                self.date_rows.setCellWidget(i, col, spin)
            second.setEnabled(legs.value() == 2)
            legs.valueChanged.connect(lambda value, w=second: w.setEnabled(value == 2))
            for signal in (legs.valueChanged, venue.currentIndexChanged, extra.toggled, pens.toggled,
                           first.valueChanged, second.valueChanged):
                signal.connect(self.rounds_changed)
            self.round_controls.append((legs, venue, extra, pens, first, second))
        self._loading = False

    def rounds_changed(self, *_):
        if self._loading:
            return
        request = self.requests[self._active.code]
        request["round_rules"], request["round_dates"] = [], []
        for legs, venue, extra, pens, first, second in self.round_controls:
            request["round_rules"].append({"legs": legs.value(), "venue": venue.currentData(),
                                           "extra_time": extra.isChecked(), "penalties": pens.isChecked()})
            request["round_dates"].append([w.value() if w.value() >= 0 else None for w in (first, second)[:legs.value()]])
        self.edited()

    def reset_rounds(self):
        request = self.requests[self._active.code]
        for field in ("round_rules", "round_dates", "group_dates"):
            request.pop(field, None)
        self.fill_rounds()
        self.edited()

    def group_days_changed(self, *_):
        dates = [self.group_date_rows.cellWidget(row, 1).value() for row in range(self.group_date_rows.rowCount())]
        self.set_field("group_dates", [day if day >= 0 else None for day in dates])

    def draw_changed(self, *_):
        method = self.draw_choice.currentData()
        self.seed.setEnabled(method == "shuffle")
        self.load_regions.setEnabled(method == "regional")
        settings = {"method": method, "seed": self.seed.value()} if method == "shuffle" else {"method": method}
        prior = self.requests[self._active.code].get("draw") or {}
        if method == "regional" and "regions" in prior:
            settings["regions"] = prior["regions"]
        self.set_field("draw", settings)
        self.show_regions(settings)

    def show_regions(self, settings):
        count = len(settings.get("regions") or {})
        self.region_note.setText(_("%d club regions loaded. The selected edition is checked again before drawing.") % count
                                 if count else _("A regional opening needs a JSON map of club IDs to region names."))
        self.region_note.setVisible(settings.get("method") == "regional")

    def import_regions(self):
        path = pick_file(self, _("Load club regions..."), "JSON (*.json)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8-sig") as source:
                settings = draw_settings({"method": "regional", "regions": json.load(source)})
        except (OSError, ValueError) as exc:
            self.region_note.setText(str(exc))
            return
        self.set_field("draw", settings)
        self.show_regions(settings)

    def update_summary(self):
        if not self.summary or not self._active:
            return
        request = self.requests.get(self._active.code)
        if not self.fl27:
            self.summary.setText(_(FL26))
            return
        if request is None:
            self.summary.setText(_("Original format. Existing competition and regulation IDs are retained."))
            return
        plan = self._plans.get(self._active.code, {})
        rules = plan.get("knockout") or (plan.get("groups_plan") or {}).get("knockout") or {}
        budget = plan.get("calendar_budget")
        text = _(PENDING)
        if self._checking:
            text += "\n" + _("Checking the current competition plan...")
        elif plan and budget:
            mode = self.mode.currentText() if hasattr(self, "mode") and isValid(self.mode) else ""
            manual = (any(day is not None for dates in request.get("round_dates") or [] for day in dates or [])
                      or any(day is not None for day in request.get("group_dates") or []))
            text += "\n" + _("%s · %d participants · %d knockout rounds · %d fixtures · %d matchdays · %s") % (
                mode, plan["participant_count"], len(rules["rounds"]), *budget,
                _("Manual dates") if manual else _("Automatic"))
        diagnostic = plan.get("diagnostic") or self._diagnostic
        if diagnostic:
            text += "\n" + diagnostic
        self.summary.setText(text)
