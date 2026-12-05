"""Domestic competition workspace. Legacy forms retain their existing field patches."""
from copy import deepcopy
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import os

from PySide6.QtCore import QSignalBlocker, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStackedWidget,
                               QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)
from shiboken6 import isValid

import leaguebuilder as B
from domestic_groups import MAX_GROUPS, MAX_GROUP_SIZE, MAX_GROUP_ENTRANTS
from domestic_knockout import MAX_ROUNDS
from domestic_calendar import Capacity, Season, cup_calendar, group_dates, runner_dates, schedule_cups
from domestic_rules import draw_clubs, draw_settings, round_rules, validate_phase_options
from .. import filecache, league_artwork, theme
from ..competition_catalog import PreviewPlayerValidation
from ..country_picker import country_flags_for
from ..editor_containers import SectionTabs
from ..i18n import _
from ..league_order import CONTINENTS, LeagueOrder
from ..pickers import country_text, search_text
from ..project import is_27
from ..ui import error, hint, pick_file, row, run_job
from .builder import PictureField, pixmap, world_copy
from .cup_editors import CupConflict, GameCupsEditor, OurCupsEditor, cup_removal_problem
from .remove_cups import RemoveCupsDialog
from .cup_removal import participation_cleanup, qualification_reassignments
from .domestic_widgets import (BEST_PLACED_HELP, DIVISION_DETAIL, AddCupDialog, ClubSelection, CupDate, CupFlow, CupMetrics, FormatPicker, FormatSwitchDialog, RoundRuleEditor, choice,
                               format_capacity, round_name, facts_grid)


ROUNDS_TAB, CALENDAR_TAB = 2, 3
PROMOTION_PLAYOFF_FORMAT = 4  # stock D2 promotion regulations in England, Spain and Italy
CONTINENT_NAMES = dict(CONTINENTS)
LEGACY_TYPES = {"game": ("league", "super"), "ours": ("national", "super", "league")}
CUP_TAGS = {"national": "NC", "league": "LC", "super": "SC"}
CUP_NAMES = {"national": "National Cup", "league": "League Cup", "super": "Super Cup"}
PENDING = "Live compatibility pending · Build disabled"
FL26 = "Advanced domestic formats require FL27. Classic cups are available in FL26."


@dataclass(frozen=True)
class Division:
    source: tuple
    name: str
    country: str
    conf: int
    season: str = ""
    clubs: int = 0
    cid: int = 0
    logo: str | None = None
    tier: int = 0
    parent: tuple | None = None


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
    enabled: bool = True
    kind: str = ""
    stock_sources: tuple = ()


def stock_divisions(clubs, members):
    """Recover only fields exactly covered by complete, disjoint division rosters."""
    field = set(clubs)
    remaining = set(field)
    if not remaining or len(remaining) != len(clubs):
        return ()
    sources = []
    for source, teams in members:
        roster = set(teams)
        if roster and roster <= field:
            if not roster <= remaining:
                return ()
            remaining -= roster
            sources.append(source)
    return tuple(sources) if not remaining else ()


def domestic_catalog(project):
    """Projected browse metadata. The Builder remains the authority on eligibility."""
    recipe, base = project.recipe, project.base
    divisions, competitions = [], []
    game_countries = {}
    if base:
        try:
            comp, regs, ents = (B.M.load(base, name) for name in ("Competition.bin", "CompetitionRegulation.bin",
                                                               "CompetitionEntry.bin"))
            cup_entries = B.competition_entry_teams(ents)
            regrow = {B.u16(regs, i + B.M.R_ID): regs[i:i + B.M.REG] for i in range(0, len(regs), B.M.REG)}
            records = {B.M.comp_cid(comp, i): comp[i:i + B.M.COMP] for i in range(0, len(comp), B.M.COMP)}
            regions = {key: B.M.dec_region(value[B.M.REGION_OFF]) for key, value in records.items()}
            leagues = B.game_league_rows(regs, cup_entries)
            parent_regs = {B.u16(regrow[rid], B.M.R_BELOW): ("original", rid) for rid, *_ in leagues}
            regional_members = {}
            game_countries = B.game_league_countries(base, leagues)
            by_region = {}
            top_regions = set()
            for reg, cid, name, clubs in leagues:
                r = regrow[reg]
                if not 0 < reg < 1024 or not B.M.get_tier(r) or B.fl26world.fmt(r) in B.fl26world.F_SEASON_HALVES:
                    continue
                country = game_countries.get(reg, "")
                conf = project.confeds.get(country, records[cid][B.M.FLAG_OFF] & 15)
                by_region.setdefault(regions[cid], (country, conf))
                if B.M.get_tier(r) == 1:
                    top_regions.add(regions[cid])
                season = "calendar" if regions[cid] in B.CALENDAR_REGIONS and country not in B.august_countries(recipe) else ""
                source = ("original", reg)
                divisions.append(Division(source, name, country, conf, season, len(clubs), cid,
                                          tier=B.M.get_tier(r), parent=parent_regs.get(reg)))
                regional_members.setdefault(regions[cid], []).append((source, clubs))
            by_cid = {}
            stock_roles = {}
            for reg, r in sorted(regrow.items()):
                cid = B.M.reg_cid(r)
                region = regions.get(cid)
                if (not 0 < reg < 1024 or r[B.M.R_TYPE] != 3 or region not in by_region or
                        B.fl26world.fmt(r) == PROMOTION_PLAYOFF_FORMAT):
                    continue
                code = B.M.code_of(records[cid])
                title = B.text(r[B.M.R_NAME:B.M.R_NAME + B.M.NAME_SLOT])
                country, conf = by_region[region]
                if region not in stock_roles:
                    stock_roles[region] = B.home_cup(regrow, regions, region), B.home_supercup(regrow, regions, region)
                national, supercup = stock_roles[region]
                supported = region in top_regions and code.endswith("_CUP") and national == reg
                if cid not in by_cid or supported:
                    role = "national" if national == reg else "super" if supercup == reg else "league"
                    sources = stock_divisions(cup_entries.get(cid, ()), regional_members[region]) if supported else ()
                    by_cid[cid] = Competition(("original", cid), title or code, country, conf, cid, reg, code, supported,
                                              kind=role, stock_sources=sources)
            competitions = list(by_cid.values())
        except (OSError, ValueError, KeyError, SystemExit):
            pass  # Missing/incomplete tables still allow editing legacy recipe rows.
    added = {l.get("name"): l for l in recipe.get("leagues") or () if l.get("name")}
    native_tiers = {key: d.tier for d in divisions for key in (d.name, str(d.source[1]))}
    native_sources = {key: d.source for d in divisions for key in (d.name, str(d.source[1]))}
    native_countries = {key: d.country for d in divisions for key in (d.name, str(d.source[1]))}
    for name, league in added.items():
        if league.get("exhibition") or league.get("others") or not league.get("name"):
            continue
        parent, seen, tier = league, {name}, 1
        country = parent.get("country") or ""
        while parent.get("above"):
            above = str(parent["above"])
            if above in seen:
                break
            seen.add(above)
            parent = added.get(above, {})
            country = country or parent.get("country") or native_countries.get(above, "")
            tier += native_tiers.get(above, 1)
        up = str(league.get("above") or "").strip()
        parent_source = ("added", up) if up in added else native_sources.get(up)
        divisions.append(Division(("added", name), name, country, project.confeds.get(country, 0),
                                  league.get("season", ""), league.get("clubs", 0), logo=league.get("logo"), tier=tier,
                                  parent=parent_source))
    return divisions, competitions, game_countries


def advanced_requests(recipe):
    values = recipe.get("advanced_domestic_cups") or ()
    return {item["code"]: deepcopy(item) for item in values
            if isinstance(item, dict) and isinstance(item.get("code"), str)}


def competition_preview(recipe, base, player_check):
    return {cup["code"]: cup for cup in B.plan(recipe, base, player_check=player_check).get("advanced_domestic_cups", ())}


def format_mode(request):
    if request.get("format") == "groups_knockout":
        return "groups"
    return "staggered" if any("entry_round" in d for d in request.get("divisions", ())) else "flexible"


def preview_arrivals(plan, sources):
    """Adapt the planner's mirrored-bracket shortcut to the staggered display contract."""
    rounds = plan["knockout"]["rounds"]
    if all(source.get("entry_round", 1) == 1 for source in sources):
        return (plan["participant_count"],) + (0,) * (len(rounds) - 1)
    return tuple(stage["incoming"] for stage in rounds)


class DomesticEditor(QWidget):
    changed = Signal()
    artwork_changed = Signal()
    requires_tables = False
    editor_fields = ("tabs", "original_logo", "mode", "participants", "division_controls", "entry_controls", "division_logos",
                     "group_boxes", "round_cards", "round_names", "group_total", "date_rows", "group_date_rows", "calendar_diagnostic",
                     "_round_plan", "_round_signature", "round_controls", "draw_choice", "seed", "seed_label",
                     "load_regions", "region_note", "participant_total", "structure_diagnostic", "capacity_bar",
                     "calendar_facts", "group_facts", "group_status", "knockout_section", "knockout_note", "participant_help", "default_rules", "apply_defaults")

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
        self._added_countries = {}
        self.bulk_sources = set()
        self.pending_removal = None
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
        self._checked_key = None
        self._shape_cache = None
        self._player_cache = None
        self._plans = {}
        self._display_plans = {}
        self._retired = False
        self._parked_editor = None
        self._diagnostic = ""
        self.flag_cache = None
        self.order = LeagueOrder(project)
        self._game_tops = ()
        if self.base:
            try:
                self._game_tops = B.game_tops(self.base)
            except (OSError, ValueError, SystemExit):
                pass
        self._game_labels = {rid: name for rid, name, _has_super in self._game_tops}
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
        self.tree.setColumnCount(2)
        header = self.tree.header()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(22)
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.setTextElideMode(Qt.ElideRight)
        self.tree.currentItemChanged.connect(self.select)
        nav.addWidget(self.tree, 1)
        nav.addWidget(hint(_("NC — National Cup  ·  LC — League Cup") + "\n" + _("SC — Super Cup")))
        self.splitter.addWidget(left)
        left.setMinimumWidth(180)
        self.right = QWidget()
        self.right.setMinimumWidth(280)
        center = QVBoxLayout(self.right)
        center.setContentsMargins(10, 0, 10, 0)
        self.heading_logo = QLabel(alignment=Qt.AlignCenter)
        self.heading_logo.setFixedSize(48, 48)
        self.heading = QLabel()
        self.heading.setObjectName("bigtitle")
        self.heading.setWordWrap(True)
        self.heading_details = hint("")
        self.heading_flag = QLabel()
        self.heading_flag.setFixedSize(22, 16)
        self.heading_flag.hide()
        heading = QWidget()
        titles = QVBoxLayout(heading)
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(1)
        titles.addWidget(self.heading)
        metadata = row(self.heading_flag, self.heading_details, stretch=False)
        metadata.layout().setStretch(1, 1)
        titles.addWidget(metadata)
        header = row(self.heading_logo, heading, stretch=False)
        header.layout().setStretch(1, 1)
        center.addWidget(header)
        self.detail = QVBoxLayout()
        center.addLayout(self.detail, 1)
        self.remove_button = QPushButton(_("Remove"), objectName="danger")
        self.remove_button.clicked.connect(self.remove_competition)
        center.addWidget(row("stretch", self.remove_button, stretch=False))
        self.remove_button.hide()
        self.splitter.addWidget(self.right)
        self.overview = QScrollArea(widgetResizable=True)
        self.overview.setFrameShape(QScrollArea.NoFrame)
        self.overview.setMinimumWidth(175)
        sidebar = QWidget()
        overview = QVBoxLayout(sidebar)
        overview.setContentsMargins(8, 0, 8, 0)
        for label in ("Competition Overview", "Competition Diagram"):
            title = QLabel(_(label))
            title.setObjectName("section")
            title.setWordWrap(True)
            overview.addWidget(title)
            if label == "Competition Overview":
                self.metrics = CupMetrics()
                overview.addWidget(self.metrics)
                self.validation_status = QLabel(objectName="section")
                overview.addWidget(self.validation_status)
                self.summary = hint("")
                self.summary.setWordWrap(True)
                overview.addWidget(self.summary)
                self.live_status = hint("")
                self.live_status.setWordWrap(True)
                overview.addWidget(self.live_status)
            else:
                self.diagram_title = title
        self.flow = CupFlow()
        overview.addWidget(self.flow)
        overview.addStretch(1)
        self.overview.setWidget(sidebar)
        self.splitter.addWidget(self.overview)
        for index, share in enumerate((20, 45, 35)):
            self.splitter.setStretchFactor(index, share)
        self.splitter.setSizes([200, 450, 350])
        self.entries = {}
        self.items = {}
        self.rows = self.entries
        self.fill_tree()
        if self.requests and self.fl27:
            self._timer.start()

    def legacy_rows(self):
        # Build only the lightweight catalog on opening. The established editor
        # and its widgets are materialized when the first legacy leaf is selected.
        def snapshot(section, sources):
            editor = dict.get(section, "editor")
            if editor is not None:
                return editor.state(), getattr(editor, sources)
            owed = section["owed"]
            draft = owed[1] if owed else None
            return (draft["state"], draft[sources]) if draft else ({}, ())

        game_state, prior_tops = snapshot(self.page.sections[0], "tops")
        our_state, prior_leagues = snapshot(self.page.sections[1], "leagues")
        have = {str(r["league"]): r for r in GameCupsEditor.refresh_inputs(self.project) if "league" in r}
        tops = {rid: (name, has_super) for rid, name, has_super in (*prior_tops, *self._game_tops)}
        for rid, (name, has_super) in tops.items():
            country = self.game_countries.get(rid, "")
            conf = self.project.confeds.get(country, 0)
            recipe = have.get(str(rid), {})
            league_enabled = bool(recipe) and recipe.get("league_cup", True)
            values = game_state.get(rid, (league_enabled,
                                          recipe.get("name"), recipe.get("logo"), recipe.get("super_cup"),
                                          recipe.get("super_name"), recipe.get("super_logo")))
            yield Competition(("game", rid, 0), values[1] or name + " " + _("League Cup"), country, conf,
                              logo=values[2], enabled=bool(values[0]))
            if not has_super:
                yield Competition(("game", rid, 1), values[4] or name + " " + _("Super Cup"), country, conf,
                                  logo=values[5], enabled=bool(values[3]))
        ours = {league["name"]: league for league in (*prior_leagues, *OurCupsEditor.refresh_inputs(self.project))}
        for league in ours.values():
            name, country = league["name"], league["country"]
            for index, (label, field) in enumerate((("National Cup", "cup"), ("Super Cup", "supercup"),
                                                       ("League Cup", "league_cup"))):
                values = our_state[name][index * 3:index * 3 + 3] if name in our_state else (
                    league.get(field), league.get(field + "_name"), league.get(field + "_logo"))
                default = "Cup" if index == 0 else label
                yield Competition(("ours", name, index), values[1] or f"{name} {_(default)}",
                                  country, self.project.confeds.get(country, 0), logo=values[2],
                                  enabled=bool(values[0]))

    def refresh_legacy(self, section):
        fresh = list(self.legacy_rows())
        if {c.key for c in fresh if c.enabled} != {c.key for c in self._legacy if c.enabled}:
            self._legacy = fresh
            self.fill_tree()
            return
        self._legacy = fresh
        for entry in (entry for entry in fresh if entry.enabled):
            entry = self.with_classic_plan(entry)
            self.entries[entry.key] = entry
            item = self.items[entry.key]
            item.setText(0, entry.title)
            item.setToolTip(0, entry.title)
            if not entry.logo:
                item.setIcon(0, QIcon())
        self.update_artwork()
        self.filter_tree(self.search.text())
        if self.active_legacy is section:
            self.select(self.tree.currentItem(), force=True)

    def fill_tree(self, key=None):
        self.can_add = bool(self.creation_catalog())
        key = key or (self._active.key if self._active else None)
        added = []
        legacy = [self.with_classic_plan(c) for c in self._legacy if c.enabled]
        anchored_codes = {entry.code for entry in legacy if entry.code}
        for code, settings in self.requests.items():
            if code in anchored_codes or ("original" in settings and any(c.code == code for c in self.originals)):
                continue
            sources = settings.get("divisions") or []
            first = next((d for d in self.divisions if sources and sources[0].get(d.source[0]) == d.source[1]), None)
            if first:
                self._added_countries[code] = first.country
            country = self._added_countries.get(code, "")
            added.append(Competition(("advanced", code), settings.get("name", code), country,
                                     self.project.confeds.get(country, first.conf if first else 0),
                                     code=code, logo=settings.get("logo"), kind=settings.get("kind", "")))
        originals = [replace(c, title=self.identities.get(str(c.cid), {}).get("name") or c.title,
                             logo=self.identities.get(str(c.cid), {}).get("logo")) for c in self.originals]
        leaves = [*originals, *legacy, *added]
        self.entries.clear()
        self.items.clear()
        with QSignalBlocker(self.tree):
            self.tree.clear()
            branches, countries = {}, {}
            def geography(entry):
                country = self.order.country(entry.country)
                return self.project.confeds.get(country, entry.conf), country

            for entry in sorted(leaves, key=lambda x: self.order.key(x.key, *geography(x), None, x.title)):
                conf, country = geography(entry)
                if conf not in branches:
                    branches[conf] = QTreeWidgetItem(self.tree, [_(CONTINENT_NAMES.get(conf, "Other"))])
                group = (conf, country)
                if group not in countries:
                    countries[group] = QTreeWidgetItem(branches[conf], [_(country or "Country unavailable")])
                kind = self.competition_kind(entry)
                original = entry.key[0] == "original"
                origin = _("game") if original else _("ours")
                item = QTreeWidgetItem(countries[group], [entry.title, f"{CUP_TAGS.get(kind, '—')} · {origin}"])
                item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
                item.setForeground(1, QColor(theme.SUBTLE if original else theme.ACCENT))
                item.setToolTip(1, _(CUP_NAMES.get(kind, "Domestic Cup")) + " · " +
                                (_("Shipped game competition") if original else _("Added or generated through Mod Studio")))
                item.setData(0, Qt.UserRole, entry.key)
                item.setToolTip(0, entry.title)
                self.entries[entry.key], self.items[entry.key] = entry, item
            self.tree.expandAll()
            item = self.items.get(key) or next(iter(self.items.values()), None)
            self.tree.setCurrentItem(item)
        self.can_remove = any(self.is_removable(entry) for entry in leaves)
        self.country_items = countries
        self.filter_tree(self.search.text())
        self.request_artwork()
        self.select(self.tree.currentItem(), force=True)

    def request_artwork(self):
        game = getattr(self.project.app, "game", None)
        cache = league_artwork.for_game(game)
        if cache:
            cache.request(game, {c.cid for c in (*self.entries.values(), *self.divisions) if c.cid},
                          self, self.update_artwork)
        self.flag_cache = country_flags_for(self.project)
        if self.flag_cache:
            self.flag_cache.request(self, [(name, 0) for _conf, name in self.country_items if name])
        self.update_artwork()

    def update_flags(self):
        if self._retired:
            return
        icons = self.flag_cache.icons if self.flag_cache else {}
        for (_conf, name), item in self.country_items.items():
            item.setIcon(0, icons.get((name, 0), QIcon()))
        country = self.order.country(self._active.country) if self._active else ""
        flag = icons.get((country, 0), QIcon())
        self.heading_flag.setPixmap(flag.pixmap(22, 16))
        self.heading_flag.setVisible(not flag.isNull())
        self.artwork_changed.emit()

    def artwork(self, path, cid, size, cache, *, then=None):
        if path:
            art = pixmap(path, size)
            if art is None or art.isNull():
                art = pixmap(world_copy(self.project, path, then=then or self.artwork_ready), size)
            if art is not None and not art.isNull():
                return art
        return cache.preview(cid, size) if cache and cid else None

    def artwork_ready(self):
        if isValid(self) and not self._retired:
            self.update_artwork()

    def update_artwork(self):
        if self._retired:
            return
        cache = league_artwork.for_game(getattr(self.project.app, "game", None))
        self.update_flags()
        for key, entry in self.entries.items():
            art = self.artwork(entry.logo, entry.cid, 48, cache)
            self.items[key].setIcon(0, QIcon(art) if art is not None else QIcon())
        if self._active and self._active.key in self.items:
            self.update_heading(self._active, self.items[self._active.key])
            self.update_division_artwork(cache)
        logo = getattr(self, "original_logo", None)
        if logo is not None and self._active:
            art = self.artwork(self._active.logo, self._active.cid, 40, cache)
            logo.view.setPixmap(art if art is not None else QPixmap())
        self.artwork_changed.emit()

    def update_division_artwork(self, cache):
        for (division, _checked, _top), label in zip(self.division_controls, self.division_logos):
            art = self.artwork(division.logo, division.cid, 28, cache)
            label.setPixmap(art if art is not None else QPixmap())

    def filter_tree(self, text):
        needle = search_text(text)
        for key, entry in self.entries.items():
            item = self.items[key]
            item.setHidden(bool(needle) and needle not in search_text(f"{entry.title} {entry.code} {item.parent().parent().text(0)}")
                           and needle not in country_text(entry.country))
        for item in self.country_items.values():
            item.setHidden(all(item.child(i).isHidden() for i in range(item.childCount())))
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setHidden(all(item.child(j).isHidden() for j in range(item.childCount())))

    def update_heading(self, entry, item):
        self.heading.setText(entry.title if entry else _("Select a competition"))
        kind = None
        if entry:
            if entry.key[0] in LEGACY_TYPES:
                kind = LEGACY_TYPES[entry.key[0]][entry.key[2]]
            else:
                kind = self.requests.get(entry.code, {}).get("kind") or entry.kind or ("national" if entry.can_customize else None)
        if entry:
            mode = _("Advanced format") if self.fl27 and entry.code in self.requests else _("Classic format")
            origin = _("Original") if entry.key[0] == "original" else _("Ours")
            self.heading_details.setText(" · ".join(filter(None, (_(entry.country), _(CUP_NAMES.get(kind, "Domestic Cup")),
                                                                  origin, mode))))
        else:
            self.heading_details.clear()
        self.heading_logo.setPixmap(item.icon(0).pixmap(QSize(48, 48)) if entry else QPixmap())
        self.heading_logo.setVisible(bool(entry and not item.icon(0).isNull()))
        icons = self.flag_cache.icons if self.flag_cache else {}
        flag = icons.get((self.order.country(entry.country), 0), QIcon()) if entry else QIcon()
        self.heading_flag.setPixmap(flag.pixmap(22, 16))
        self.heading_flag.setVisible(not flag.isNull())

    def select(self, item, _previous=None, *, force=False):
        entry = self.entries.get(item.data(0, Qt.UserRole) if item else None)
        if not force and entry is self._active:
            return
        previous = getattr(self, "tabs", None)
        tab = previous.currentIndex() if previous and isValid(previous) else 0
        old = self._active
        parked = self._parked_editor
        reusable = not force and parked and parked[:2] == (entry, self._version)
        if reusable:
            self._parked_editor = None
        elif force or (parked and parked[1] != self._version):
            if parked:
                parked[2]["tabs"].deleteLater()
            self._parked_editor = None
        keep = not force and old and previous and self.requests.get(old.code) and self.fl27
        if keep:
            if self._parked_editor:
                self._parked_editor[2]["tabs"].deleteLater()
            self._parked_editor = old, self._version, {field: self.__dict__[field] for field in self.editor_fields
                                                       if field in self.__dict__}
        self._active = entry
        self.active_legacy = None
        while self.detail.count():
            widget = self.detail.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                if not (keep and widget is previous):
                    widget.deleteLater()
        for field in self.editor_fields:
            self.__dict__.pop(field, None)
        self.tabs = None
        self.original_logo = None
        self._round_signature = None
        self._round_plan = None
        self.calendar_diagnostic = None
        self.structure_diagnostic = None
        self.division_controls = []
        self.division_logos = []
        self.update_heading(entry, item)
        if entry is None:
            self.detail.addStretch(1)
        elif entry.key[0] in LEGACY_TYPES and entry.code not in self.requests:
            self.mount_legacy(entry)
        elif reusable:
            self.__dict__.update(parked[2])
            self.detail.addWidget(self.tabs, 1)
            self.tabs.show()
            self.load_round_tab(self.tabs.currentIndex())
            self.update_division_artwork(league_artwork.for_game(getattr(self.project.app, "game", None)))
        else:
            with theme.quiet(self.right):
                self.mount_advanced(entry, tab)
            self.update_division_artwork(league_artwork.for_game(getattr(self.project.app, "game", None)))
        self.remove_button.setVisible(self.removable())
        self.update_summary()
        self.page.domestic_selection_changed()

    def legacy_cells(self, entry_key):
        source, key, index = entry_key
        section = self.page.sections[source == "ours"]
        editor = section["editor"]
        if editor is None or key not in editor.keys():
            return section, ()
        values = editor.rows[editor.keys().index(key)]
        return section, values[1][index * 3:index * 3 + 3] if source == "ours" else values[1 + index * 3:4 + index * 3]

    def mount_legacy(self, entry):
        self.active_legacy, cells = self.legacy_cells(entry.key)
        if not cells:
            self.detail.addWidget(hint(_("This competition's classic settings are unavailable.")))
            return
        holder = QWidget()
        top = QFormLayout(holder)
        top.setContentsMargins(0, 0, 0, 0)
        form = self.section_card(top, "Competition details")
        name = QLineEdit(cells[1].text(), placeholderText=cells[1].placeholderText())
        name.setMaximumWidth(335)
        logo = PictureField(cells[2].path, 40, compact=True, project=self.project)
        self.original_logo = logo
        for label, widget, original in zip(("Name", "Logo"), (name, logo), cells[1:]):
            form.addRow(_(label), widget)
            widget.setEnabled(original.isEnabled())
            widget.setToolTip(original.toolTip())
        name.textChanged.connect(cells[1].setText)
        name.textChanged.connect(lambda value: self.update_legacy_label(entry.key, value, logo.path))

        def logo_changed():
            cells[2].path = logo.path
            cells[2].show_it()
            cells[2].changed()
            self.update_legacy_label(entry.key, name.text(), logo.path)

        logo.changed = logo_changed
        mode = self.section_card(top, "Format mode")
        self.format_selector(mode, False, self.can_plan_classic(entry))
        if self.competition_kind(entry) != "super":
            mode.addRow(hint(_("Advanced planning keeps this cup's Classic slot. Apply any Classic edits before changing format.")
                             if self.fl27 else _(FL26)))
        self.identity_section(top, entry.code, entry.cid, entry.reg)
        scroll = QScrollArea(widgetResizable=True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(holder)
        self.detail.addWidget(scroll, 1)

    def update_legacy_label(self, key, name, logo):
        entry = self.entries[key]
        item = self.items[key]
        default = self.legacy_name(key)
        self.entries[key] = self._active = replace(entry, title=name.strip() or default, logo=logo)
        item.setText(0, self._active.title)
        item.setToolTip(0, self._active.title)
        art = self.artwork(logo, entry.cid, 48, league_artwork.for_game(getattr(self.project.app, "game", None)))
        item.setIcon(0, QIcon(art) if art is not None else QIcon())
        self.update_heading(self._active, item)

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
        return self.changed_requests() | {("identity", cid) for cid in self.changed_identities()} | self.bulk_sources

    def changed_requests(self):
        return {code for code in self.baseline.keys() | self.requests.keys()
                if self.baseline.get(code) != self.requests.get(code)}

    def changed_identities(self):
        return {cid for cid in self.identity_base.keys() | self.identities.keys()
                if self.identity_base.get(cid) != self.identities.get(cid)}

    def draft(self):
        return {"view": self.view_state(), "base": self.base, "baseline": deepcopy(self.baseline),
                "requests": deepcopy(self.requests), "identity_base": deepcopy(self.identity_base),
                "identities": deepcopy(self.identities), "added_countries": dict(self._added_countries),
                "bulk_sources": set(self.bulk_sources), "pending_removal": deepcopy(self.pending_removal)}

    def can_rebase(self, recipe):
        return (self.baseline == advanced_requests(recipe)
                and self.identity_base == ((recipe.get("edits") or {}).get("competitions") or {}))

    def accept_applied(self):
        self.baseline = deepcopy(self.requests)
        self.identity_base = deepcopy(self.identities)
        self.bulk_sources.clear()
        self.pending_removal = None

    def restore_draft(self, draft):
        self._added_countries = dict(draft.get("added_countries", {}))
        self.bulk_sources = set(draft.get("bulk_sources", ()))
        self.pending_removal = deepcopy(draft.get("pending_removal"))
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
        self.order = LeagueOrder(self.project)
        self._display_plans = {}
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

    def plan_inputs(self):
        base = self.project.base
        stamps = tuple(filecache.stamp(os.path.join(base, name)) for name in
                       ("Country.bin", "Team.bin", "Player.bin", "PlayerAssignment.bin")) if base else ()
        return self.page.table_inputs(), stamps, self.fl27

    def check_plan(self):
        if self._retired or self._checking or not self.fl27 or not self.project.base:
            return
        recipe, base, version = self.project.recipe, self.project.base, self._version
        try:
            proposed = deepcopy(self.proposed(recipe))
        except CupConflict as exc:
            self._diagnostic = str(exc)
            self.update_summary()
            return
        generation = getattr(self.project, "_gen", None)
        inputs = self.plan_inputs()
        world_key = id(recipe), generation, inputs
        classic_check = self.restored_classic_slots()
        local_fields = ("round_rules", "round_dates", "group_dates", "draw")
        topology = [{k: v for k, v in request.items() if k not in local_fields}
                    if isinstance(request, dict) else request for request in proposed]
        shape_key = world_key, topology, classic_check
        plan_key = world_key, proposed, classic_check
        cached_shape = self._shape_cache
        player_check = (self._player_cache[1] if self._player_cache and self._player_cache[0] == world_key
                        else PreviewPlayerValidation())
        if self._checked_key == plan_key and not player_check.assets:
            if self._checked[:3] != (version, generation, inputs):
                self.accept_plan(version, generation, inputs, self._checked[-1])
            return
        self._checking = True
        draft = dict(recipe, advanced_domestic_cups=topology)
        divisions = {division.source: division for division in self.divisions}
        self.update_summary()

        def done(result, shape=None):
            if not isValid(self):
                return
            self._checking = False
            if self._retired:
                return
            if (recipe is not self.project.recipe or base != self.project.base or version != self._version
                    or generation != getattr(self.project, "_gen", None) or inputs != self.plan_inputs()):
                self._timer.start()
                return
            self._player_cache = world_key, player_check
            self._shape_cache = (shape_key, shape) if shape is not None else None
            self._checked_key = plan_key if shape is not None else None
            self.accept_plan(version, generation, inputs, result)

        def check(_progress):
            try:
                shape = None
                if cached_shape and cached_shape[0] == shape_key:
                    previous_assets = player_check.assets
                    if previous_assets:
                        player_check.check(draft)
                    if previous_assets == player_check.assets:
                        shape = cached_shape[1]
                if shape is None:
                    shape = competition_preview(draft, base, player_check.check) if proposed or classic_check else {}
            except (B.BuildError, ValueError, OSError) as exc:
                return ({}, str(exc).replace("Top N", _("Best Placed Teams"))), None
            plans = {}
            for request in proposed:
                plan = plans[request["code"]] = dict(shape[request["code"]])
                plan.update({k: request[k] for k in local_fields if k in request})
                plan["division_sources"] = request.get("divisions", ())
                plan["preview_mode"] = format_mode(request)
                if plan["preview_mode"] == "staggered":
                    plan["entry_arrivals"] = preview_arrivals(plan, plan["division_sources"])
                try:
                    validate_phase_options(request)
                    if not request.get("format"):
                        raise ValueError(_("Choose a competition format and select divisions to check this plan."))
                    scope = dict(plan)
                    scope.pop("draw", None)  # drawing requires the current edition's club evidence
                    settings = draw_settings(request["draw"]) if "draw" in request else {"method": "seeded"}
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
                    division = divisions.get(("original", first["original"]) if "original" in first else
                                             ("added", first["added"]))
                    season = Season(2027, not division or division.season != "calendar")
                    plan["european_season"] = season.european
                    if "round_dates" in scope:
                        bracket = scope.get("knockout") or scope["groups_plan"]["knockout"]
                        rules = round_rules(scope.get("round_rules"), len(bracket["rounds"]))
                        if isinstance(scope["round_dates"], list):
                            for i, (days, rule) in enumerate(zip(scope["round_dates"], rules)):
                                if rule["legs"] == 1 and isinstance(days, list) and any(d is not None for d in days[1:]):
                                    raise ValueError(_("%s has a saved return date with single-leg rules. Use two legs to edit that date, or restore automatic dates.")
                                                     % round_name(i, bracket["rounds"]))
                    model = cup_calendar(scope, season, range(1, plan["participant_count"] + 1))
                    # Check the cup's own dates only. Live availability is not known.
                    schedule = schedule_cups([model], [], Capacity(max(e.matches for e in model.events), model.matches,
                                                                    model.fixtures, model.dates, model.kinds))
                    plan["calendar_budget"] = (model.matches, len(model.events))
                    plan["automatic_round_dates"] = runner_dates(model, schedule)
                    plan["automatic_group_dates"] = group_dates(model, schedule)
                except ValueError as exc:
                    plan["diagnostic"] = str(exc).replace("Top N", _("Best Placed Teams"))
            return (plans, ""), shape

        run_job(check, lambda result: done(*result), lambda trace: done(({}, trace.strip().splitlines()[-1])))

    def accept_plan(self, version, generation, inputs, result):
        self._checked = (version, generation, inputs, result)
        self._plans, self._diagnostic = result
        self._display_plans = self._plans
        if self.tabs and self._active and self._active.code in self._plans and (
                self._round_signature is not None or self.tabs.currentIndex() in (ROUNDS_TAB, CALENDAR_TAB)):
            self.fill_rounds()
        self.update_summary()
        self.changed.emit()

    def apply(self, recipe):
        dirty = self.dirty_keys()
        if not dirty:
            return False
        if self.base != self.project.base:
            raise CupConflict(_("The game tables changed. Your draft is kept; Discard to reload the current project."))
        proposed = self.proposed(recipe)
        if any(code in self.requests for code in self.changed_requests()) or self.restored_classic_slots():
            if not is_27(getattr(self.project.app, "game", None)):
                raise CupConflict(_(FL26))
            if not self._checked or self._checked[:3] != (self._version, getattr(self.project, "_gen", None), self.plan_inputs()):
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

    def retire(self):
        self._retired = True
        self._timer.stop()

    def edited(self, *, remount=False):
        self._version += 1
        self._plans, self._diagnostic = {}, ""
        if remount:
            self._display_plans = {code: plan for code, plan in self._display_plans.items() if code != self._active.code}
            self.select(self.tree.currentItem(), force=True)
        if self.fl27:
            self._timer.start()
        self.update_summary()
        self.changed.emit()

    def eligible(self, entry):
        request = self.requests.get(entry.code, {})
        chosen = {(k, v) for source in request.get("divisions", ()) for k, v in source.items() if k in ("original", "added")}
        country = self.order.country(entry.country)
        return [d for d in self.divisions if (country and self.order.country(d.country) == country) or d.source in chosen]

    @staticmethod
    def division_rank(division):
        return division.tier or float("inf"), division.name.casefold(), division.source[0], str(division.source[1])

    def original_start(self, entry):
        divisions = self.eligible(entry)
        highest = min(divisions, key=self.division_rank, default=None)
        fallback = (highest.source,) if highest else ()
        stock = entry.stock_sources
        if not stock or not highest:
            return fallback, False
        by_source = {d.source: d for d in divisions}
        if any(source not in by_source for source in stock):
            return fallback, False
        # Only complete divisions can be recovered. The Classic "first clubs" expansion
        # has different sporting semantics from previous-edition Best Placed Teams.
        if len(stock) == 1:
            parent = by_source[stock[0]]
            lowers = [d for d in divisions if d.parent == parent.source and d.source[0] == "added"]
            if lowers:
                configured = {l["name"]: l for l in self.project.recipe.get("leagues", ())}
                active = [d for d in lowers if not configured[d.source[1]].get("cup_top_only")]
                if active:
                    if len(lowers) != 1:
                        return fallback, False
                    lower = active[0]
                    full = parent.clubs + lower.clubs
                    field = configured[lower.source[1]].get("cup_field")
                    if B.cup_takes_both(entry.reg, full) and (not field or (field == full and field in B.BRACKET_SIZES)):
                        stock += (lower.source,)
                    elif field or any(parent.clubs < n < full and B.cup_takes_both(entry.reg, n)
                                      for n in B.BRACKET_SIZES):
                        return fallback, False
        configured_joins = {l["name"] for l in self.project.recipe.get("leagues", ()) if l.get("cup_join")}
        if any(d.source[0] == "added" and d.source[1] in configured_joins and d.parent in stock for d in divisions):
            return fallback, False
        return stock, True

    def new_sources(self, country, kind, anchor):
        divisions = [d for d in self.divisions if self.order.country(d.country) == country]
        if kind == "national" and divisions:
            return [min(divisions, key=self.division_rank).source]
        sources = [anchor]
        for division in sorted(divisions, key=self.division_rank):
            if division.source not in sources and division.parent in sources:
                sources.append(division.source)
        return sources

    def legacy_host(self, key):
        source, host, _index = key
        if source == "ours":
            return host
        return self._game_labels.get(host, str(host))

    def legacy_name(self, key):
        source, _host, index = key
        kind = LEGACY_TYPES[source][index]
        return f"{self.legacy_host(key)} {_('Cup' if kind == 'national' else CUP_NAMES[kind])}"

    def occupied_cup_roles(self):
        roles = {(self.order.country(c.country), c.kind): "original" for c in self.originals
                 if c.kind in ("national", "super")}
        for c in self.originals:
            if c.can_customize:
                roles[(self.order.country(c.country), "national")] = "original"
        for rid, _name, exists in self._game_tops:
            if exists:
                roles[(self.order.country(self.game_countries.get(rid)), "super")] = "original"
        for c in self._legacy:
            kind = LEGACY_TYPES[c.key[0]][c.key[2]]
            if c.enabled and kind in ("national", "super"):
                roles.setdefault((self.order.country(c.country), kind), "added")
        for code, request in self.requests.items():
            if request.get("kind") == "national" and code in self._added_countries:
                roles.setdefault((self.order.country(self._added_countries[code]), "national"), "added")
        return roles

    def creation_catalog(self):
        choices = {}
        by_key = {c.key: c for c in self._legacy}
        occupied = self.occupied_cup_roles()
        calendar = {d.source[1] for d in self.divisions if d.source[0] == "added" and d.season == "calendar"}
        for c in self._legacy:
            source, host, index = c.key
            kind = LEGACY_TYPES[source][index]
            country = self.order.country(c.country)
            if not country:
                continue
            options = choices.setdefault(country, {})
            if c.enabled or (country, kind) in occupied or (self.pending_removal and c.key in self.pending_removal[0]):
                continue
            if source == "ours" and ((kind == "super" and not by_key[(source, host, 0)].enabled)
                                      or (kind == "league" and host in calendar)):
                continue
            options.setdefault(f"legacy:{kind}", []).append((c.key, self.legacy_host(c.key)))
        if self.fl27:
            for division in self.divisions:
                if division.country:
                    country = self.order.country(division.country)
                    options = choices.setdefault(country, {})
                    for kind in ("national", "league"):
                        if (country, kind) not in occupied:
                            options.setdefault(f"advanced:{kind}", []).append((division.source, division.name))
        return choices

    def creation_unavailable(self, country, kind):
        role = _(CUP_NAMES[kind])
        occupied = self.occupied_cup_roles().get((country, kind))
        if occupied:
            message = _("%s already has a %s.") % (_(country), role)
            return message + (" " + _("Edit the original in Domestic.") if occupied == "original" else "")
        hosts = [c for c in self._legacy if self.order.country(c.country) == country
                 and LEGACY_TYPES[c.key[0]][c.key[2]] == kind]
        if kind == "super" and hosts and all(c.key[0] == "ours" for c in hosts):
            return _("Enable a National Cup for an eligible added league first.")
        if kind == "league" and hosts:
            if all(c.enabled for c in hosts):
                return _("The eligible divisions already have League Cups.")
            calendar = {d.source[1] for d in self.divisions if d.source[0] == "added" and d.season == "calendar"}
            if all(c.enabled or c.key[0] == "ours" and c.key[1] in calendar for c in hosts):
                return _("Classic League Cups cannot be added to calendar-year divisions.")
        if kind == "super":
            return _("This country has no eligible division for a Classic Super Cup.")
        return _("No eligible division is available in this country.")

    def add_competition(self):
        catalog = self.creation_catalog()
        if not catalog:
            return
        dialog = AddCupDialog(self, catalog)
        if dialog.exec():
            country, choice, host = dialog.country.currentData(), dialog.route, dialog.host.currentData()
            name = dialog.name.text().strip() or dialog.name.placeholderText()
            if choice.startswith("advanced:"):
                self.create_competition(country, choice.split(":")[1], name, dialog.logo.path, tuple(host))
            else:
                self.create_legacy(tuple(host), name, dialog.logo.path)
        dialog.deleteLater()

    def create_competition(self, country, kind, name, logo=None, source=None):
        routes = self.creation_catalog().get(country, {}).get(f"advanced:{kind}", ())
        key = next((key for key, _label in routes if source is None or source == key), None)
        if key is None or not name.strip():
            return
        stem = "".join(B.ascii_letters(name).upper().split())[:16] or "CUP"
        stem = "FL_ADV_" + ("".join(c for c in stem if c.isascii() and c.isalnum()) or "CUP")
        codes = self.requests.keys() | {entry.code for entry in self.originals}
        code, suffix = stem, 1
        while code in codes:
            suffix += 1
            code = f"{stem[:22]}_{suffix}"
        self.requests[code] = {"name": name, "code": code, "kind": kind, "format": "knockout",
                               "divisions": [dict([d]) for d in self.new_sources(country, kind, key)]}
        self._added_countries[code] = country
        if logo:
            self.requests[code]["logo"] = logo
        self.search.clear()
        self.fill_tree(("advanced", code))
        self.edited()
        return code

    def create_legacy(self, key, name, logo=None):
        if not any(tuple(host) == key for options in self.creation_catalog().values()
                   for option, hosts in options.items() if option.startswith("legacy:") for host, _label in hosts):
            return
        _section, cells = self.legacy_cells(key)
        if not cells or not cells[0].isEnabled() or cells[0].isChecked():
            return
        cells[1].setText(name if name != self.legacy_name(key) else "")
        if logo:
            cells[2].path = logo
            cells[2].show_it()
            cells[2].changed()
        cells[0].setChecked(True)
        self._legacy = list(self.legacy_rows())
        self.search.clear()
        self.fill_tree(key)

    @staticmethod
    def competition_kind(entry):
        source = entry.key[0]
        return LEGACY_TYPES[source][entry.key[2]] if source in LEGACY_TYPES else (
            entry.kind or ("national" if entry.can_customize else ""))

    def is_removable(self, entry):
        if entry.key[0] == "advanced":
            return not self.requests.get(entry.code, {}).get("original")
        return entry.key[0] in LEGACY_TYPES and entry.enabled

    def removable(self):
        return bool(self._active and self.is_removable(self._active))

    def country_search(self, query):
        return lambda country: query in country_text(country or "")

    def removal_plan(self, selected, *, recipe=None, staged=False):
        recipe = self.project.recipe if recipe is None else recipe
        leagues = {row["name"]: row for row in recipe.get("leagues", ())}
        eligible = {key for key, entry in self.entries.items() if self.is_removable(entry)}
        keys = set(selected)
        prior_keys = self.pending_removal[0] if not staged and self.pending_removal else set()
        if not staged and keys - eligible:
            raise CupConflict(_("An original or unavailable competition cannot be removed."))
        section = self.page.sections[1]
        editor = dict.get(section, "editor")
        owed = section["owed"]
        draft = owed[1] if owed else None
        state = editor.state() if editor is not None else draft["state"] if draft else {}
        hosts = {host for source, host, role in (key for key in keys if key[0] == "ours") if role == 0}
        for host in hosts:
            sibling = ("ours", host, 1)
            if (leagues.get(host, {}).get("supercup") or state.get(host, (False,) * 4)[3]) and sibling not in keys | prior_keys:
                if staged or sibling not in eligible:
                    raise CupConflict(_("%s: its dependent Super Cup cannot be safely removed.") % host)
                keys.add(sibling)
        for key in sorted(keys, key=str):
            if key[0] in LEGACY_TYPES:
                if problem := cup_removal_problem(recipe, key, removing=keys | prior_keys, leagues=leagues, reassigning=True):
                    title = self.entries[key].title if key in self.entries else str(key[1])
                    raise CupConflict(f"{title}: {problem}")
        changes, moves = qualification_reassignments(self.project, recipe, hosts)
        return keys, changes, moves, participation_cleanup(leagues, hosts)

    def prepare_removals(self, recipe):
        if self.pending_removal is None:
            return False
        keys, changes, _moves, cleanup = self.pending_removal
        if self.removal_plan(keys, recipe=recipe, staged=True) != self.pending_removal:
            raise CupConflict(_("Removal dependencies changed. Discard the draft and review the removal again."))
        if changes:
            from .. import qualification_data as Q
            recipe.update(Q.preview(recipe, changes))
        if cleanup:
            names = {league for _cup, league in cleanup}
            recipe["leagues"] = [dict(row) if row["name"] in names else row for row in recipe["leagues"]]
            for row in recipe["leagues"]:
                if row["name"] in names:
                    row.pop("cup_join", None)
        return bool(changes or cleanup)

    def remove_competition(self):
        if self.removable():
            self.remove_cups({self._active.key})

    def remove_cups(self, selected=None):
        dialog = RemoveCupsDialog(self)
        if selected:
            dialog.selected.update(selected)
            dialog.update_selection()
            dialog.show_review()
        self.project.changed.connect(dialog.reject)
        try:
            accepted = dialog.exec()
            if accepted:
                self.stage_removals(dialog.selected, bulk=True, expected=dialog.reviewed)
        finally:
            self.project.changed.disconnect(dialog.reject)
            dialog.deleteLater()

    def stage_removals(self, keys, *, bulk=False, expected=None):
        if not keys:
            return
        try:
            planned = self.removal_plan(keys)
            if expected is not None and planned != expected:
                raise CupConflict(_("Removal dependencies changed. Review the selection again."))
            keys = planned[0]
            if self.pending_removal:
                prior = self.pending_removal
                if self.removal_plan(prior[0], staged=True) != prior:
                    raise CupConflict(_("An earlier removal changed. Discard the draft and review it again."))
                planned = self.removal_plan(keys | prior[0], staged=True)
            bulk = bulk or bool(planned[1] or planned[3]) or len(keys) > 1
        except CupConflict as exc:
            error(self, _("Remove Cups"), str(exc))
            return
        indexes = {}
        advanced = False
        # Resolve every legacy target before editing any draft.
        legacy = []
        for key in keys:
            if key[0] in LEGACY_TYPES:
                source, host, role = key
                if source not in indexes:
                    editor = self.page.sections[source == "ours"]["editor"]
                    indexes[source] = dict(zip(editor.keys(), editor.rows)) if editor is not None else {}
                row_data = indexes[source].get(host)
                control = ((row_data[1][role * 3] if source == "ours" else row_data[1 + role * 3])
                           if row_data else None)
                if control is None or not control.isChecked():
                    error(self, _("Remove Cups"), _("The available competitions changed. Select the cups again."))
                    return
                legacy.append(control)
        if bulk:
            self.pending_removal = planned
            self.bulk_sources.update(key[0] for key in keys)
        for key in keys:
            code = self.entries[key].code
            if key[0] == "advanced" or self.requests.get(code, {}).get("classic"):
                advanced = True
                self.requests.pop(code)
                self._added_countries.pop(code, None)
        for control in legacy:
            if bulk:
                with QSignalBlocker(control):
                    control.setChecked(False)
            else:
                control.setChecked(False)
        for source in indexes:
            section = self.page.sections[0 if source == "game" else 1]
            self.page.update_section(section)
        self._legacy = list(self.legacy_rows())
        self.remove_tree_entries(keys)
        if advanced:
            self.edited()
        else:
            self.changed.emit()

    def remove_tree_entries(self, keys):
        was_selected = self._active and self._active.key in keys
        with QSignalBlocker(self.tree):
            for key in keys:
                item = self.items.pop(key)
                self.entries.pop(key)
                country = item.parent()
                country.removeChild(item)
            for address, country in tuple(self.country_items.items()):
                if not country.childCount():
                    continent = country.parent()
                    continent.removeChild(country)
                    self.country_items.pop(address)
                    if not continent.childCount():
                        self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(continent))
            self.filter_tree(self.search.text())
            if was_selected:
                first = next((item for item in self.items.values() if not item.isHidden()), None)
                self.tree.setCurrentItem(first)
        self.can_add = bool(self.creation_catalog())
        self.can_remove = any(self.is_removable(entry) for entry in self.entries.values())
        if was_selected:
            self.select(self.tree.currentItem(), force=True)
        else:
            self.page.domestic_selection_changed()

    def with_classic_plan(self, entry):
        source, host, _role = entry.key
        anchor = {"source": source, "host": host}
        code = next((code for code, request in self.requests.items()
                     if request.get("classic") == anchor and request["kind"] == self.competition_kind(entry)), "")
        return replace(entry, code=code) if code else entry

    def restored_classic_slots(self):
        if not self.fl27 or not self.project.base:
            return ()
        removed = self.pending_removal[0] if self.pending_removal else ()
        slots = []
        for code in self.baseline.keys() - self.requests.keys():
            request = self.baseline[code]
            if not isinstance(owner := request.get("classic"), dict):
                continue
            source = owner.get("source")
            roles = LEGACY_TYPES.get(source, ())
            if request.get("kind") not in roles or "host" not in owner:
                continue
            key = (source, owner["host"], roles.index(request["kind"]))
            if key in self.entries and key not in removed:
                slots.append(key)
        return tuple(sorted(slots, key=str))

    def restoring_classic(self):
        return bool(self._active and self._active.key in self.restored_classic_slots())

    def can_plan_classic(self, entry):
        source, host, role = entry.key
        if not self.fl27 or not self.project.base or self.competition_kind(entry) == "super":
            return False
        section = self.page.sections[source == "ours"]
        owner = section["editor"]
        if owner is None or host in owner.dirty_keys():
            return False
        associated = ("original" if source == "game" else "added", host)
        return any(division.source == associated for division in self.divisions)

    def format_selector(self, form, advanced, switchable):
        self.opt_in = choice(((False, _("Classic")), (True, _("Advanced · Planning only"))), advanced)
        self.opt_in.setEnabled(switchable)
        self.opt_in.currentIndexChanged.connect(self.choose_format)
        form.addRow(_("Mode"), self.opt_in)

    def choose_format(self):
        enabled = self.opt_in.currentData()
        current = self._active.code in self.requests
        if enabled == current:
            return
        with QSignalBlocker(self.opt_in):
            self.opt_in.setCurrentIndex(self.opt_in.findData(current))
        if self.confirm_format_switch(enabled):
            self.customize(enabled)

    def confirm_format_switch(self, enabled):
        dialog = FormatSwitchDialog(self, self._active.title, enabled)
        try:
            return bool(dialog.exec())
        finally:
            dialog.deleteLater()

    def customize(self, enabled):
        entry = self._active
        key = entry.key
        request = self.requests.get(entry.code, {})
        if enabled and key[0] in LEGACY_TYPES and self.can_plan_classic(entry):
            source, host, _role = key
            kind = self.competition_kind(entry)
            digest = sha256(repr((source, host, kind)).encode()).hexdigest()[:15].upper()
            code = "FL_ADV_C" + digest
            if code in self.requests:
                error(self, _("Format mode"), _("This planning identifier is already in use."))
                return
            anchor = ("original" if source == "game" else "added", host)
            divisions = self.new_sources(self.order.country(entry.country), "league", anchor)
            self.requests[code] = {"kind": kind, "code": code, "format": "knockout",
                                   "classic": {"source": source, "host": host},
                                   "divisions": [dict([division]) for division in divisions]}
            self.fill_tree(key)
            self.edited()
            return
        if enabled and self.fl27 and entry.can_customize and entry.code not in self.requests:
            divisions, _recovered = self.original_start(entry)
            self.requests[entry.code] = {"kind": "national", "code": entry.code, "format": "knockout",
                                        "original": {"cid": entry.cid, "reg": entry.reg},
                                        "divisions": [dict([division]) for division in divisions]}
        elif not enabled and (request.get("original") or request.get("classic")):
            self.requests.pop(entry.code)
            if request.get("classic"):
                self.fill_tree(key)
                self.edited()
                return
        else:
            return
        self.edited(remount=True)

    def mount_advanced(self, entry, tab):
        request = self.requests.get(entry.code, {})
        original = entry.key[0] == "original" or bool(request.get("original"))
        self.tabs = SectionTabs()
        self.tabs.tabBar().setUsesScrollButtons(True)
        self.tabs.tabBar().setStyleSheet("QTabBar::tab { padding-left: 8px; padding-right: 8px; }"
                                       f"QTabBar::tab:disabled {{ color: {theme.DIM}; }}")
        self.detail.addWidget(self.tabs, 1)
        forms = []
        for title in ("Basics", "Participants", "Rounds & Rules", "Calendar"):
            body = QWidget()
            content = QVBoxLayout(body)
            content.setContentsMargins(0, 0, 0, 0)
            form = QFormLayout()
            form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
            content.addLayout(form)
            content.addStretch(1)
            scroll = QScrollArea(widgetResizable=True)
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setWidget(body)
            if title == "Participants":
                participant_page = QWidget()
                participant_footer = QVBoxLayout(participant_page)
                participant_footer.setContentsMargins(0, 0, 0, 0)
                participant_footer.addWidget(scroll, 1)
                self.tabs.addTab(participant_page, _(title))
            else:
                self.tabs.addTab(scroll, _(title).replace("&", "&&"))
            forms.append(form)
        general, participants, structure, calendar = forms
        details = self.section_card(general, "Competition details")
        native = entry.key[0] == "original"
        name = QLineEdit(request.get("name", entry.title))
        anchored = bool(request.get("classic"))
        name.setMaximumWidth(335)
        name.setReadOnly(not native and (original or anchored or not self.fl27))
        name.textEdited.connect(lambda value: self.set_identity("name", value) if native else self.set_field("name", value))
        details.addRow(_("Name"), name)
        logo = PictureField(entry.logo if native or anchored else request.get("logo"), 40, compact=True, project=self.project)
        self.original_logo = logo
        logo.setEnabled(native or (not original and not anchored and self.fl27))
        logo.changed = lambda: self.set_identity("logo", logo.path) if native else self.set_field("logo", logo.path)
        if native and not logo.path:
            icon = self.items[entry.key].icon(0).pixmap(40, 40)
            logo.view.setPixmap(icon)
        details.addRow(_("Logo"), logo)
        identity = request.get("original") or {"cid": entry.cid, "reg": entry.reg}
        mode_form = self.section_card(general, "Format mode")
        self.format_selector(mode_form, bool(request), bool(original and request) or
                             anchored and entry.key[0] in LEGACY_TYPES or bool(self.fl27 and entry.can_customize))
        if anchored:
            mode_form.addRow(hint(
                _("The Classic slot, artwork and qualifying references are retained. Restore Classic to edit its identity or build this cup.")
                if entry.key[0] in LEGACY_TYPES else
                _("The associated Classic slot is unavailable. Restore it in the league settings, or remove this Advanced plan.")))
        elif not original:
            mode_form.addRow(hint(_("This cup has no Classic registration to restore. Changing its implementation would replace its identity.")))
        if original:
            unlocked = (_("Advanced unlocks division selection, configurable rounds, match rules and dates.")
                        if self.fl27 and entry.can_customize else
                        _(FL26) if not self.fl27 else _("Advanced customization is unavailable for this original competition."))
            mode_form.addRow(hint(unlocked))
            if not request and self.fl27 and native and entry.can_customize:
                sources, recovered = self.original_start(entry)
                start = (_("Starts with the original cup’s verified participating divisions.") if recovered else
                         _("Starts with the highest eligible division because the original field could not be recovered as complete divisions.")
                         if sources else _("No eligible starting division was found."))
                mode_form.addRow(hint(start))
        for i in range(1, len(forms)):
            self.tabs.setTabEnabled(i, bool(request and self.fl27))
            if not (request and self.fl27):
                self.tabs.setTabToolTip(i, _("Enable advanced format in Basics to unlock this tab.")
                                        if self.fl27 and entry.can_customize else
                                        _("Advanced format is unavailable for this competition or game."))
        if not request or not self.fl27:
            self.identity_section(general, entry.code, identity["cid"], identity["reg"])
            return

        mode = format_mode(request)
        self.mode = FormatPicker(mode)
        self.mode.changed.connect(self.change_mode)
        self.section(general, "Competition format")
        general.addRow(self.mode)
        capacity_note = hint(_("Offline planning supports up to %d knockout rounds. Fixture and scheduling limits also apply.") % MAX_ROUNDS)
        general.addRow(capacity_note)
        self.section(participants, "Eligible divisions")
        self.participants = QVBoxLayout()
        division_list = QWidget()
        division_list.setLayout(self.participants)
        participants.addRow(division_list)
        self.participant_total = hint("")
        self.participant_total.setWordWrap(True)
        self.capacity_bar = QProgressBar(textVisible=False)
        self.capacity_bar.setFixedHeight(7)
        participant_footer.addWidget(self.participant_total)
        participant_footer.addWidget(self.capacity_bar)
        self.participant_help = hint(_(BEST_PLACED_HELP))
        self.participant_help.setWordWrap(True)
        participants.addRow(self.participant_help)
        self.structure_diagnostic = hint("")
        self.structure_diagnostic.setWordWrap(True)
        self.group_status = None
        if mode == "groups":
            group_form = self.section_card(structure, "Group stage")
            controls = QWidget()
            grid = QGridLayout(controls)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(6)
            group_form.addRow(controls)
            self.group_boxes = {}
            limits = (("groups", "Groups", 1, MAX_GROUPS), ("size", "Clubs per group", 2, MAX_GROUP_SIZE),
                      ("qualifiers", "Qualifiers per group", 1, MAX_GROUP_SIZE))
            spec = request["group_stage"]
            for index, (key, label, lo, hi) in enumerate(limits):
                control = QSpinBox(minimum=lo, maximum=hi, value=spec[key])
                control.setMaximumWidth(82)
                self.group_boxes[key] = control
                grid.addWidget(QLabel(_(label)), index // 2 * 2, index % 2)
                grid.addWidget(control, index // 2 * 2 + 1, index % 2)
                control.valueChanged.connect(self.group_changed)
            meetings = QComboBox()
            for label, legs in (("Single round robin", 1), ("Double round robin", 2)):
                meetings.addItem(_(label), legs)
            meetings.setCurrentIndex(meetings.findData(spec["legs"]))
            meetings.setMaximumWidth(190)
            self.group_boxes["legs"] = meetings
            grid.addWidget(QLabel(_("Group format")), 2, 1)
            grid.addWidget(meetings, 3, 1)
            meetings.currentIndexChanged.connect(self.group_changed)
            facts, self.group_facts = facts_grid(("Selected clubs", "Group capacity", "Qualifying clubs"), columns=3)
            group_form.addRow(facts)
            self.group_status = hint("")
            group_form.addRow(self.group_status)
            group_form.addRow(self.structure_diagnostic)
            group_form.addRow(hint(_("Limits: %d clubs, %d groups, %d clubs per group.")
                                   % (MAX_GROUP_ENTRANTS, MAX_GROUPS, MAX_GROUP_SIZE)))
            self.knockout_note = hint("")
            structure.addRow(self.knockout_note)
        else:
            structure.addRow(self.structure_diagnostic)
        self.knockout_section = QWidget()
        knockout_form = QFormLayout(self.knockout_section)
        knockout_form.setContentsMargins(0, 0, 0, 0)
        defaults = self.section_card(knockout_form, "Default Round Rules")
        self.default_rules = RoundRuleEditor(round_rules(None, 1)[0])
        defaults.addRow(self.default_rules)
        self.apply_defaults = QPushButton(_("Apply to All Rounds"), objectName="primary")
        self.apply_defaults.clicked.connect(self.apply_round_defaults)
        defaults.addRow(row(self.apply_defaults))
        self.section(knockout_form, "Knockout rounds")
        pairing_help = _("The draw and previous-round results determine the first and second teams in each pairing.")
        knockout_form.addRow(hint(pairing_help))
        self.round_cards = QWidget()
        rounds_layout = QVBoxLayout(self.round_cards)
        rounds_layout.setContentsMargins(0, 0, 0, 0)
        rounds_layout.setSpacing(9)
        knockout_form.addRow(self.round_cards)
        restore = QPushButton(_("Reset Round Rules"))
        restore.clicked.connect(self.reset_rounds)
        knockout_form.addRow(row(restore))
        structure.addRow(self.knockout_section)
        self.date_rows = self.table(("Round", "First leg", "Return leg"))
        self.date_rows.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.date_rows.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column in (1, 2):
            self.date_rows.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.group_date_rows = self.table(("Group matchday", "Date")) if mode == "groups" else None
        if self.group_date_rows is not None:
            header = self.group_date_rows.horizontalHeader()
            header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        scheduling = self.section_card(calendar, "Scheduling overview")
        facts, self.calendar_facts = facts_grid(("Scheduling mode", "Season", "Automatic dates", "Matchdays"))
        scheduling.addRow(facts)
        scheduling.addRow(hint(_("Dates are estimates until the full competition calendar is available. Pick a date in any cell to override it.")))
        dates_form = self.section_card(calendar, "Round dates")
        self.calendar_diagnostic = hint("")
        self.calendar_diagnostic.setWordWrap(True)
        dates_form.addRow(self.calendar_diagnostic)
        if self.group_date_rows is not None:
            dates_form.addRow(self.group_date_rows)
        dates_form.addRow(self.date_rows)
        reset = QPushButton(_("Restore automatic dates"))
        reset.clicked.connect(self.reset_dates)
        dates_form.addRow(row("stretch", reset, stretch=False))
        self.section(general, "Draw settings")
        if mode != "groups":
            settings = request.get("draw") or {"method": "seeded"}
            options = (
                ("seeded", "Seeded", "Uses selected division order, then club ID for All Teams or previous standings for Best Placed Teams. The bracket gives byes to earlier positions, with advancing clubs ahead of new arrivals. There is no additional strength ranking."),
                ("shuffle", "Random", "Shuffles clubs within each entry round before the bracket assigns byes. The same draw number and club IDs reproduce the same order, even in a new edition."),
                ("regional", "Regional", "Pairs opening-round clubs within their region. In an odd region its first club takes a bye. Missing assignments or too few same-region pairs invalidate the draw. Later rounds follow the bracket."),
            )
            self.draw_choice = FormatPicker(settings["method"], options)
            self.seed = QSpinBox(minimum=-2147483648, maximum=2147483647, value=settings.get("seed", 0))
            self.seed.setMaximumWidth(135)
            self.draw_choice.changed.connect(self.draw_changed)
            self.seed.valueChanged.connect(self.draw_changed)
            general.addRow(self.draw_choice)
            self.seed_label = QLabel(_("Draw number"))
            self.seed.setToolTip(_("The same draw can be reconstructed from this number and the same clubs. Live save recovery is pending."))
            general.addRow(self.seed_label, self.seed)
            self.load_regions = QPushButton(_("Load club regions..."))
            self.load_regions.clicked.connect(self.import_regions)
            self.region_note = hint("")
            self.region_note.setWordWrap(True)
            general.addRow(row(self.load_regions))
            general.addRow(self.region_note)
            self.show_regions(settings)
        else:
            general.addRow(hint(_("Group allocation uses the selected division and club order. Knockout pairings use group finish position, then group order. These stages have fixed draw rules.")))
        self.identity_section(general, "" if anchored else entry.code, identity["cid"], identity["reg"])
        self.fill_participants()
        self.tabs.currentChanged.connect(self.load_round_tab)
        self.tabs.setCurrentIndex(tab if self.tabs.isTabEnabled(tab) else 0)

    def load_round_tab(self, index):
        if index in (ROUNDS_TAB, CALENDAR_TAB) and (self._round_signature is None or
                (index == CALENDAR_TAB and not self.date_rows.rowCount())):
            self.fill_rounds()

    @staticmethod
    def section(form, title):
        label = QLabel(_(title), objectName="section")
        label.setContentsMargins(0, 5, 0, 2)
        form.addRow(label)

    @classmethod
    def identity_section(cls, parent, code, cid, reg):
        form = cls.section_card(parent, "Competition identity")
        for title, value in (("Competition code", code), ("Competition ID", cid), ("Regulation ID", reg)):
            label = hint(str(value) if value else "—")
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            form.addRow(hint(_(title)), label)
        if not cid or not reg:
            form.addRow(hint(_("Builder assigns IDs for generated competitions.")))

    @classmethod
    def section_card(cls, parent, title):
        panel = QFrame(objectName="card")
        form = QFormLayout(panel)
        form.setContentsMargins(12, 6, 12, 10)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(7)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        cls.section(form, title)
        parent.addRow(panel)
        return form

    @staticmethod
    def table(headers):
        table = QTableWidget(0, len(headers))
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setHorizontalHeaderLabels([_(header) for header in headers])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(34)
        return table

    @staticmethod
    def size_rows(table):
        header = table.horizontalHeader().sizeHint().height()
        table.setFixedHeight(header + 34 * max(1, min(table.rowCount(), 8)) + 4)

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
            self.items[entry.key].setToolTip(0, title)
            if name == "logo":
                art = self.artwork(value, entry.cid, 48, league_artwork.for_game(getattr(self.project.app, "game", None)))
                self.items[entry.key].setIcon(0, QIcon(art) if art is not None else QIcon())
            self.update_heading(self._active, self.items[entry.key])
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
        self.items[entry.key].setToolTip(0, self._active.title)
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
        self.edited(remount=True)

    def fill_participants(self):
        request = self.requests[self._active.code]
        selected = {(key, value): source for source in request.get("divisions", ())
                    for key, value in source.items() if key in ("original", "added")}
        self.division_controls, self.division_logos, self.entry_controls = [], [], {}
        eligible = self.eligible(self._active)
        known = {d.source for d in eligible}
        eligible += [Division(key, _("Unavailable division: %s") % key[1], "", 0)
                     for key in selected if key not in known]
        controls_by_division = {}
        for division in sorted(eligible, key=self.division_rank):
            source = selected.get(division.source) or {}
            checked = QCheckBox(checked=bool(source))
            checked.setAccessibleName(division.name)
            top = ClubSelection(max(division.clubs, source.get("top", 0), 1), source.get("top", 0))
            top.setEnabled(checked.isChecked())
            top.setAccessibleName(_("Club selection for %s") % division.name)
            logo = QLabel(alignment=Qt.AlignCenter)
            logo.setFixedSize(28, 28)
            name = QLabel(division.name, objectName="cardtitle", wordWrap=True)
            level = _("Division %d") % division.tier if division.tier else _("Division")
            meta = hint(f"{level} · " + (_("%d clubs") % division.clubs if division.clubs else _("Club count unavailable")))
            names = QWidget()
            text = QVBoxLayout(names)
            text.setContentsMargins(0, 0, 0, 0)
            text.setSpacing(1)
            text.addWidget(name)
            text.addWidget(meta)
            controls = [top]
            if self.mode.currentData() == "staggered":
                stage = choice(((i, _("Round %d") % i) for i in range(1, MAX_ROUNDS + 1)), source.get("entry_round", 1))
                stage.setAccessibleName(_("Entry round for %s") % division.name)
                stage.setEnabled(checked.isChecked())
                stage.setMaximumWidth(95)
                stage.currentIndexChanged.connect(self.participants_changed)
                checked.toggled.connect(stage.setEnabled)
                self.entry_controls[division.source] = stage
                controls.append(stage)
            panel = QFrame(objectName="card" if source else "")
            layout = QHBoxLayout(panel)
            layout.setContentsMargins(6, 4, 6, 4)
            layout.addWidget(checked)
            layout.addWidget(logo)
            layout.addWidget(names, 1)
            for control in controls:
                layout.addWidget(control)
            checked.toggled.connect(top.setEnabled)
            checked.toggled.connect(lambda on, card=panel: self.mark_division(card, on))
            checked.toggled.connect(self.participants_changed)
            top.changed.connect(self.participants_changed)
            self.participants.addWidget(panel)
            controls_by_division[division.source] = ((division, checked, top), logo)
        # Editor rows sort by tier; recipe additions still follow the original catalog order.
        for division in eligible:
            controls, logo = controls_by_division[division.source]
            self.division_controls.append(controls)
            self.division_logos.append(logo)

    @staticmethod
    def mark_division(panel, selected):
        panel.setObjectName("card" if selected else "")
        theme.repolish(panel)

    def participants_changed(self, *_):
        request = self.requests[self._active.code]
        previous = [(key, value) for source in request.get("divisions", ())
                    for key, value in source.items() if key in ("original", "added")]
        active = {d.source: top.value() for d, check, top in self.division_controls if check.isChecked()}
        result = []
        for key in dict.fromkeys([*previous, *active]):
            if key not in active:
                continue
            source = dict([key])
            if active[key]:
                source["top"] = active[key]
            if key in self.entry_controls:
                source["entry_round"] = self.entry_controls[key].currentData()
            result.append(source)
        self.set_field("divisions", result)

    def group_changed(self, *_):
        values = {key: control.currentData() if key == "legs" else control.value()
                  for key, control in self.group_boxes.items()}
        self.set_field("group_stage", values)

    def update_capacity(self, request):
        selections = [(division, top.value()) for division, selected, top in self.division_controls if selected.isChecked()]
        maximum = format_capacity(self.mode.currentData())
        count = sum(top or division.clubs for division, top in selections)
        known = all(division.clubs for division, _top in selections)
        self.capacity_bar.setRange(0, maximum)
        self.capacity_bar.setValue(min(count, maximum))
        division_count = _("1 division") if len(selections) == 1 else _("%d divisions") % len(selections)
        line = (_("%d / %d participants · %s") % (count, maximum, division_count) if known else
                _("Participant total unavailable · %s · limit %d") % (division_count, maximum))
        if known and count > maximum:
            line += "\n" + _("Over capacity by %d clubs. Adjust the selection or choose a format with more capacity.") % (count - maximum)
        elif known:
            line += " · " + _("%d places remaining") % (maximum - count)
        self.participant_total.setText(line)
        self.participant_help.setVisible(any(top for _division, top in selections))
        if self.group_status is not None:
            groups = request["group_stage"]
            places = groups["groups"] * groups["size"]
            qualified = groups["groups"] * groups["qualifiers"]
            for label, value in zip(self.group_facts, (count if known else "—", places, qualified)):
                label.setText(str(value))
            messages = []
            if not known:
                messages.append(_("The selected club count is unavailable. Check the selected divisions."))
            elif count > places:
                messages.append(_("%d clubs still need places. Increase the number or size of the groups.") % (count - places))
            elif places > count:
                messages.append(_("%d group places are unfilled. Reduce the number or size of the groups, or add clubs.") % (places - count))
            elif count <= MAX_GROUP_ENTRANTS:
                messages.append(_("All selected clubs fit into the configured groups."))
            if places > MAX_GROUP_ENTRANTS or known and count > MAX_GROUP_ENTRANTS:
                messages.append(_("The group stage supports up to %d clubs. Reduce the field and group capacity to fit.") % MAX_GROUP_ENTRANTS)
            if groups["qualifiers"] > groups["size"]:
                messages.append(_("Set qualifiers per group to no more than the number of clubs per group."))
            elif qualified < 2:
                messages.append(_("At least two clubs must qualify for the knockout. Increase the number of qualifiers or groups."))
            self.group_status.setText("\n".join(messages))

    def scheduling_summary(self, request, displayed, rounds, budget):
        if not rounds:
            for label in self.calendar_facts:
                label.setText("—")
            return
        try:
            rules = round_rules(request.get("round_rules"), len(rounds), require_winner=False)
        except ValueError:
            rules = round_rules(None, len(rounds))
        group_slots = (displayed.get("groups_plan") or {}).get("group_matchdays", 0)
        saved_rounds = request.get("round_dates")
        saved_groups = request.get("group_dates")
        saved_rounds = saved_rounds if isinstance(saved_rounds, list) else []
        saved_groups = saved_groups if isinstance(saved_groups, list) else []
        manual = sum(day is not None for day in saved_groups[:group_slots])
        for dates, rule in zip(saved_rounds, rules):
            if isinstance(dates, list):
                manual += sum(day is not None for day in dates[:rule["legs"]])
        slots = group_slots + sum(rule["legs"] for rule in rules)
        mode = _("Automatic") if not manual else _("Manual") if manual == slots else _("Mixed")
        season = (_("July–June") if displayed["european_season"] else _("January–December")) if "european_season" in displayed else "—"
        for label, value in zip(self.calendar_facts, (mode, season, f"{slots - manual} / {slots}", budget[1] if budget else "—")):
            label.setText(str(value))

    def fill_rounds(self):
        entry = self._active
        request = self.requests.get(entry.code, {})
        plan = self._plans.get(entry.code) or self._round_plan or {}
        bracket = (plan.get("knockout") or (plan.get("groups_plan") or {}).get("knockout") or {}).get("rounds", [])
        count = len(bracket)
        if not count:
            return
        self._round_plan = plan
        group_days = (plan.get("groups_plan") or {}).get("group_matchdays", 0)
        signature = group_days, tuple((stage["entrants"], len(stage["ties"]), stage["byes"], stage.get("incoming", 0))
                                     for stage in bracket)
        if signature == self._round_signature:
            if self.tabs.currentIndex() == CALENDAR_TAB and not self.date_rows.rowCount():
                self.mount_calendar(plan, request)
            self.show_dates(plan)
            return
        self._round_signature = signature
        try:
            rules = round_rules(request.get("round_rules"), count, require_winner=False)
        except ValueError:
            rules = round_rules(None, count)
        self._loading = True
        self.round_controls = []
        if self.group_date_rows is not None:
            self.group_date_rows.setRowCount(0)
        self.date_rows.setRowCount(0)
        layout = self.round_cards.layout()
        while layout.count():
            widget = layout.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.round_names = []
        for i, (stage, rule) in enumerate(zip(bracket, rules)):
            name = round_name(i, bracket)
            self.round_names.append(name)
            card = QFrame(objectName="card")
            content = QVBoxLayout(card)
            content.setContentsMargins(12, 11, 12, 11)
            content.setSpacing(6)
            label = QLabel(name, objectName="section")
            ties = len(stage["ties"])
            clubs = stage["entrants"]
            details = hint("")
            label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)
            details.setToolTip(_("A tie decides which of two clubs advances, over one match or two legs."))
            reset = QPushButton(_("Reset rules"))
            reset.setAccessibleName(_("Reset Round Rules"))
            reset.setToolTip(_("Reset the rules for this round. Scheduled dates are kept."))
            reset.clicked.connect(lambda _checked=False, index=i: self.reset_round(index))
            heading = row(label, details, reset, stretch=False)
            heading.layout().setStretch(1, 1)
            content.addWidget(heading)
            if stage["byes"]:
                byes = hint(_("1 bye · 1 club advances directly to the next round.") if stage["byes"] == 1 else
                            _("%d byes · these clubs advance directly to the next round.") % stage["byes"])
                byes.setToolTip(_("A bye advances a club directly to the next round."))
                content.addWidget(byes)
            controls = RoundRuleEditor(rule)
            content.addWidget(controls)
            def describe(*_args, details=details, clubs=clubs, ties=ties, controls=controls):
                matches = ties * controls.legs.currentData()
                details.setText(" · ".join((_("1 club") if clubs == 1 else _("%d clubs") % clubs,
                                           _("1 tie") if ties == 1 else _("%d ties") % ties,
                                           _("1 match") if matches == 1 else _("%d matches") % matches)))
            describe()
            controls.legs.currentIndexChanged.connect(describe)
            controls.changed.connect(lambda index=i: self.save_round(index))
            layout.addWidget(card)
            self.round_controls.append((controls, None, None))
        self._loading = False
        if self.tabs.currentIndex() == CALENDAR_TAB:
            self.mount_calendar(plan, request)
        self.show_dates(plan)

    def mount_calendar(self, plan, request):
        if self.group_date_rows is not None:
            days = (plan.get("groups_plan") or {}).get("group_matchdays", 0)
            self.group_date_rows.setRowCount(days)
            saved = request.get("group_dates")
            saved = saved if isinstance(saved, list) else []
            for i in range(days):
                self.group_date_rows.setItem(i, 0, QTableWidgetItem(str(i + 1)))
                day = CupDate(saved[i] if i < len(saved) and type(saved[i]) is int and 0 <= saved[i] < 365 else None)
                day.changed.connect(self.group_days_changed)
                self.group_date_rows.setCellWidget(i, 1, day)
            self.size_rows(self.group_date_rows)
        self.date_rows.setRowCount(len(self.round_controls))
        for i, (control, _first, _second) in enumerate(self.round_controls):
            legs = control.legs
            self.date_rows.setItem(i, 0, QTableWidgetItem(self.round_names[i]))
            first = CupDate(self.saved_date(i, 0))
            first.changed.connect(lambda index=i, day=first: self.set_round_date(index, 0, day.day()))
            self.date_rows.setCellWidget(i, 1, first)
            returned = QStackedWidget()
            message = hint(_("Not applicable"))
            message.setWordWrap(False)
            returned.addWidget(message)
            self.date_rows.setCellWidget(i, 2, returned)
            self.round_controls[i] = control, first, None
            legs.currentIndexChanged.connect(lambda _, control=legs, index=i, stack=returned:
                                             self.return_date(index, stack, control.currentData()))
            self.return_date(i, returned, legs.currentData())
        self.size_rows(self.date_rows)
        self.update_return_column()

    def saved_date(self, index, leg):
        all_dates = self.requests[self._active.code].get("round_dates")
        dates = all_dates[index] if isinstance(all_dates, list) and index < len(all_dates) else None
        day = dates[leg] if isinstance(dates, list) and leg < len(dates) else None
        return day if type(day) is int and 0 <= day < 365 else None

    def return_date(self, index, stack, legs):
        saved = self.saved_date(index, 1)
        date = CupDate.year.addDays(saved).toString("MMM d") if saved is not None else ""
        label = stack.widget(0)
        label.setText(_("Conflict · %s") % date if date else _("Not applicable"))
        label.setToolTip(_("Saved date conflict · %s") % date if date else "")
        if legs == 2 and stack.count() == 1:
            day = CupDate(saved)
            day.changed.connect(lambda: self.set_round_date(index, 1, day.day()))
            stack.addWidget(day)
            self.round_controls[index] = (*self.round_controls[index][:-1], day)
        stack.setCurrentIndex(legs - 1)
        self.update_return_column()

    def update_return_column(self):
        visible = any(control.legs.currentData() == 2 or self.saved_date(i, 1) is not None
                      for i, (control, *_dates) in enumerate(self.round_controls))
        self.date_rows.setColumnHidden(2, not visible)

    def show_dates(self, plan):
        dates = plan.get("automatic_round_dates", ())
        for i, (*_rules, first, second) in enumerate(self.round_controls):
            if first is not None:
                first.suggest(dates[i][0] if i < len(dates) else None)
                if second is not None:
                    second.suggest((dates[i][1] or None) if i < len(dates) else None)
        if self.group_date_rows is not None:
            days = plan.get("automatic_group_dates", ())
            for i in range(self.group_date_rows.rowCount()):
                self.group_date_rows.cellWidget(i, 1).suggest(days[i] if i < len(days) else None)

    def save_round(self, index):
        request = self.requests[self._active.code]
        saved = request.get("round_rules")
        rules = list(saved) if isinstance(saved, list) and len(saved) == len(self.round_controls) else [
            {} for _ in self.round_controls]
        rules[index] = self.round_controls[index][0].rule()
        self.set_field("round_rules", rules)

    def apply_round_defaults(self):
        if not self.apply_defaults.isEnabled() or not self.round_controls:
            return
        rule = self.default_rules.rule()
        for index in range(len(self.round_controls)):
            self.set_round_control(index, rule)
        self.set_field("round_rules", [rule.copy() for _ in self.round_controls])

    def reset_round(self, index):
        self.set_round_control(index, round_rules(None, 1)[0])
        self.save_round(index)

    def set_round_control(self, index, rule):
        control = self.round_controls[index][0]
        control.set_rule(rule)

    def set_round_date(self, index, leg, day):
        request = self.requests[self._active.code]
        prior = request.get("round_dates")
        schedule = list(prior) if isinstance(prior, list) else []
        schedule.extend([None] * max(0, len(self.round_controls) - len(schedule)))
        values = schedule[index]
        days = list(values) if isinstance(values, list) else []
        count = self.round_controls[index][0].legs.currentData()
        days.extend([None] * max(0, count - len(days)))
        days[leg] = day
        schedule[index] = days
        self.set_field("round_dates", schedule)

    def reset_rounds(self):
        request = self.requests[self._active.code]
        request.pop("round_rules", None)
        default = round_rules(None, 1)[0]
        for index in range(len(self.round_controls)):
            self.set_round_control(index, default)
        self.edited()

    def reset_dates(self):
        request = self.requests[self._active.code]
        for field in ("round_dates", "group_dates"):
            request.pop(field, None)
        self._round_signature = None
        self.fill_rounds()
        self.edited()

    def group_days_changed(self, *_):
        self.set_field("group_dates", [self.group_date_rows.cellWidget(row, 1).day()
                                       for row in range(self.group_date_rows.rowCount())])

    def draw_changed(self, *_):
        method = self.draw_choice.currentData()
        settings = {"method": method, "seed": self.seed.value()} if method == "shuffle" else {"method": method}
        prior = self.requests[self._active.code].get("draw") or {}
        if method == "regional" and "regions" in prior:
            settings["regions"] = prior["regions"]
        self.set_field("draw", settings)
        self.show_regions(settings)

    def show_regions(self, settings):
        method = settings["method"]
        self.seed.setVisible(method == "shuffle")
        self.seed_label.setVisible(method == "shuffle")
        self.load_regions.setVisible(method == "regional")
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
        entry = self._active
        request = self.requests.get(entry.code) if entry else None
        self.validation_status.setVisible(bool(request and self.fl27))
        self.page.recheck_plan.setEnabled(not self._checking)
        if not entry or not request or not self.fl27:
            if not entry:
                message = _("Select a cup to view its competition plan.")
            else:
                message = _("Classic format") + "\n" + (
                    _("Original competition · edit its name or logo. Competition and regulation IDs are retained.")
                    if entry.cid else _("Generated competition · edit its name and logo or manage it through the classic cup settings."))
                if not self.fl27:
                    message += "\n" + _(FL26)
            self.summary.setText(message)
            self.metrics.hide()
            self.diagram_title.hide()
            self.flow.hide()
            self.live_status.clear()
            self.flow.render(())
            return
        plan = self._plans.get(entry.code)
        self.metrics.show()
        self.diagram_title.show()
        self.flow.show()
        displayed = self._display_plans.get(entry.code, {})
        diagnostic = (plan or {}).get("diagnostic") or self._diagnostic
        public_diagnostic = diagnostic.removeprefix(f"{entry.code}: ") if diagnostic else ""
        status = (_("Invalid plan") if diagnostic else _("Valid offline plan") if plan and not self._checking
                  else _("Checking plan") if self._checking or self._timer.isActive() else _("Plan pending"))
        self.validation_status.setText(status)
        lines = []
        rounds = (displayed.get("knockout") or (displayed.get("groups_plan") or {}).get("knockout") or {}).get("rounds", ())
        budget = displayed.get("calendar_budget")
        self.metrics.show_values((displayed.get("participant_count"), budget[0] if budget else None,
                                  len(rounds) if rounds else None, budget[1] if budget else None))
        self.update_capacity(request)
        self.scheduling_summary(request, displayed, rounds, budget)
        if "participant_count" in displayed:
            if displayed.get("groups_plan"):
                title = _("Groups + Knockout")
            elif displayed.get("preview_mode") == "staggered":
                title = _("Staggered Knockout")
            else:
                title = _("Flexible Knockout")
            lines.append(title)
            if budget:
                manual = (any(day is not None for dates in displayed.get("round_dates") or [] for day in dates or [])
                          or any(day is not None for day in displayed.get("group_dates") or []))
                lines.append(_("Manual dates · checked within cup") if manual else _("Automatic calendar · provisional"))
            if plan is None:
                lines.append(_("Showing the previous checked plan"))
        if diagnostic:
            lines.append(public_diagnostic)
        self.live_status.setText(_(PENDING))
        text = "\n".join(lines)
        if self.summary.text() != text:
            self.summary.setText(text)
        for label in (self.calendar_diagnostic, self.structure_diagnostic):
            if label is not None:
                label.setText(public_diagnostic)
                label.setToolTip(diagnostic or "")
                label.setHidden(not diagnostic)
        topology_matches = (bool(rounds) and displayed.get("division_sources") == request.get("divisions")
                            and displayed.get("group_stage") == request.get("group_stage"))
        self.apply_defaults.setEnabled(topology_matches)
        if self.group_status is not None:
            hide_knockout = not topology_matches or bool(diagnostic and not plan)
            self.knockout_section.setHidden(hide_knockout)
            self.knockout_note.setText(_("Knockout rounds appear once the current group settings produce a valid bracket."))
            self.knockout_note.setVisible(hide_knockout)
        stages = []
        if displayed.get("groups_plan"):
            spec = displayed["group_stage"]
            stages.append((_("Group stage"), _("%d groups of %d · %d qualify per group\n%d knockout qualifiers") %
                           (spec["groups"], spec["size"], spec["qualifiers"], rounds[0]["entrants"])))
        sources = displayed.get("division_sources", ())
        arrivals = displayed.get("entry_arrivals", ())
        names = {division.source: division.name for division in self.divisions} if arrivals else {}
        for i, stage in enumerate(rounds):
            title = round_name(i, rounds)
            ties = len(stage["ties"])
            body = _("%d clubs") % stage["entrants"] + " · " + (_("1 tie") if ties == 1 else _("%d ties") % ties)
            notes = []
            if stage["byes"]:
                notes.append(_("1 bye") if stage["byes"] == 1 else _("%d byes") % stage["byes"])
            if arrivals and arrivals[i]:
                cohort = [names.get(("original", d["original"]) if "original" in d else ("added", d["added"]), "")
                          for d in sources if d.get("entry_round", 1) == i + 1]
                notes.append(_("%d enter: %s") % (arrivals[i], ", ".join(c for c in cohort if c)))
            stages.append((title, body, *notes))
        if rounds:
            stages.append((_("Champion"), _("Winner of the final")))
        elif diagnostic:
            stages.append((_("Plan invalid"), public_diagnostic))
        self.flow.render(stages)

    @staticmethod
    def centered(widget):
        cell = QWidget()
        layout = QVBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(widget, 0, Qt.AlignCenter)
        return cell
