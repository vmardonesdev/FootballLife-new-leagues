"""Read-only league relationships for the shared Domestic cup management workspace."""
from dataclasses import dataclass
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHeaderView, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout

from .. import league_artwork, qualification_data as Q
from ..i18n import _
from ..ui import hint, row
from .domestic import CUP_NAMES, CUP_TAGS, domestic_catalog
from .builder import pixmap, world_copy


@dataclass(frozen=True)
class LeagueCupLink:
    key: tuple
    name: str
    kind: str
    mode: str
    relation: str
    logo: str = ""
    cid: int = 0


def league_cup_links(project, league):
    recipe = project.recipe
    name = league["name"]
    requests = [r for r in recipe.get("advanced_domestic_cups", ()) if isinstance(r, dict)]
    by_owner = {(r["classic"]["host"], r["kind"]): r for r in requests
                if isinstance(r.get("classic"), dict) and r["classic"].get("source") == "ours"
                and "host" in r["classic"] and "kind" in r}
    known = {l["name"]: l for l in recipe.get("leagues", ())}
    parent = known.get(league.get("above"))
    grandparent = known.get(parent.get("above")) if parent else None
    owners = [(league, 0)] + ([(parent, 1)] if parent else []) + ([(grandparent, 2)] if grandparent else [])
    result, attached = [], set()
    for owner, distance in owners:
        if owner.get("above") or owner.get("exhibition") or owner.get("others"):
            continue
        for role, (kind, field) in enumerate((("national", "cup"), ("super", "supercup"), ("league", "league_cup"))):
            if not owner.get(field) or (kind == "super" and not owner.get("cup")):
                continue
            request = by_owner.get((owner["name"], kind))
            source = next((d for d in (request or {}).get("divisions", ()) if d.get("added") == name), None)
            if request:
                if not source and distance:
                    continue
                relation = _("Best Placed Teams · %d") % source["top"] if source and "top" in source else (
                    _("All Teams") if source else _("Associated division"))
                if source and "entry_round" in source:
                    relation += " · " + _("Round %d") % source["entry_round"]
                attached.add(request["code"])
            else:
                if distance and (kind == "super" or distance == 2 and (kind != "national" or not league.get("cup_join"))):
                    continue
                relation = (_("League champion qualifies") if kind == "super" else
                            _("National Cup entry enabled") if distance == 2 else
                            _("Linked division") if distance else _("Associated division"))
            result.append(LeagueCupLink(("ours", owner["name"], role),
                                        owner.get(field + "_name") or f"{owner['name']} {_(CUP_NAMES[kind] if kind != 'national' else 'Cup')}",
                                        kind, "Advanced" if request else "Classic", relation, owner.get(field + "_logo") or ""))
    divisions, originals = (), ()
    if any(r.get("original") and any(d.get("added") == name for d in r.get("divisions", ())) for r in requests) or (
            league.get("above") and (str(league["above"]).isdigit() or parent and str(parent.get("above")).isdigit())):
        divisions, originals, _countries = domestic_catalog(project)
    stock = {cup.code: cup for cup in originals}
    for request in requests:
        source = next((d for d in request.get("divisions", ()) if d.get("added") == name), None)
        if not source or request.get("code") in attached:
            continue
        anchor = request.get("classic")
        original = stock.get(request.get("code"))
        if anchor:
            role = 0 if request["kind"] == "national" or anchor["source"] == "game" else 2
            key = anchor["source"], anchor["host"], role
        else:
            key = original.key if original else ("advanced", request["code"])
        relation = _("Best Placed Teams · %d") % source["top"] if "top" in source else _("All Teams")
        if "entry_round" in source:
            relation += " · " + _("Round %d") % source["entry_round"]
        edits = (recipe.get("edits") or {}).get("competitions", {}).get(str(original.cid), {}) if original else {}
        owner = known.get(anchor["host"], {}) if anchor else {}
        field = "cup" if request["kind"] == "national" else "league_cup"
        slot = next((r for r in recipe.get("game_cups", ()) if anchor and anchor["source"] == "game"
                     and str(r.get("league")) == str(anchor["host"])), {})
        title = (edits.get("name") or (original.title if original else
                 owner.get(field + "_name") or slot.get("name") or request.get("name") or
                 (f"{anchor['host']} {_(CUP_NAMES[request['kind']])}" if anchor else request["code"])))
        result.append(LeagueCupLink(key, title, request["kind"], "Advanced", relation,
                                    edits.get("logo") or owner.get(field + "_logo") or slot.get("logo") or request.get("logo") or "",
                                    original.cid if original else 0))
    attached_keys = {link.key for link in result}
    above = league.get("above") if not parent else parent.get("above") if league.get("cup_join") else None
    if str(above).isdigit():
        reg = int(above)
        slot = next((row for row in recipe.get("game_cups", ())
                     if Q.B.qualification_regulation_id(row.get("league")) == reg), {})
        key = ("game", reg, 0)
        division = next((d for d in divisions if d.source == ("original", reg)), None)
        if not parent and division and slot and slot.get("league_cup", True) and key not in attached_keys and not any(
                r.get("classic") == {"source": "game", "host": reg} for r in requests):
            result.append(LeagueCupLink(key, slot.get("name") or f"{division.name} {_('League Cup')}",
                                        "league", "Classic", _("Linked division"),
                                        slot.get("logo") or ""))
        for cup in originals:
            if cup.key not in attached_keys and cup.kind == "national" and ("original", reg) in cup.stock_sources:
                result.append(LeagueCupLink(cup.key, cup.title, cup.kind, "Classic",
                                            _("Stock cup expansion"), cid=cup.cid))
    return result


class LeagueDomesticLinks(QFrame):
    def __init__(self, dialog):
        super().__init__(objectName="card")
        self.dialog = dialog
        self.project = dialog.project
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(QLabel(_("Domestic competition relationships"), objectName="section"))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([_("Competition"), _("Relationship"), ""])
        self.tree.setIconSize(QSize(28, 28))
        self.tree.setMaximumHeight(176)
        self.tree.setWordWrap(True)
        layout.addWidget(self.tree)
        self.note = hint("")
        self.button = QPushButton(_("Open Domestic Cups"))
        self.button.clicked.connect(lambda: self.open_workspace())
        layout.addWidget(self.note)
        layout.addWidget(row(self.button))
        self.loaded = None
        self.project.changed.connect(self.refresh_visible)

    def refresh_visible(self):
        if self.isVisible():
            self.refresh()

    def refresh(self):
        key = id(self.project.recipe), getattr(self.project, "_gen", None)
        if self.loaded == key or self.dialog.orig is None:
            return
        self.loaded = key
        self.tree.clear()
        league = self.project.league(self.dialog.orig["name"])
        links = league_cup_links(self.project, league) if league else []
        cache = league_artwork.for_game(getattr(self.project.app, "game", None))
        for link in links:
            origin = _("Original") if link.key[0] == "original" else _("Ours")
            metadata = " · ".join((CUP_TAGS[link.kind], origin, _(link.mode)))
            item = QTreeWidgetItem(self.tree, [link.name, f"{metadata}\n{link.relation}", ""])
            item.setSizeHint(0, QSize(0, 47))
            item.setToolTip(0, link.name)
            item.setToolTip(1, _(CUP_NAMES[link.kind]) + "\n" + item.text(1))
            edit = QPushButton(_("Edit Cup"))
            edit.clicked.connect(lambda _checked=False, key=link.key: self.open_workspace(key))
            self.tree.setItemWidget(item, 2, edit)
            item.setData(0, Qt.UserRole, link.key)
            if (art := pixmap(link.logo, 28) or pixmap(world_copy(self.project, link.logo), 28)
                    or (cache.preview(link.cid, 28) if cache and link.cid else None)):
                item.setIcon(0, QIcon(art))
        self.tree.setVisible(bool(links))
        self.tree.setFixedHeight(min(176, 39 + 47 * len(links)))
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tree.setColumnWidth(2, 87)
        self.note.setText(_("Manage cup details in Domestic Cups. League-specific settings remain below.") if links else
                          _("This league has no domestic cup relationships yet. Open Domestic Cups to find or create a cup."))

    def open_workspace(self, key=None):
        from PySide6.QtCore import QTimer

        dialog = self.dialog
        if dialog.editor_values() != dialog.initial_values:
            self.note.setText(_("Save or discard the league edits before opening Domestic Cups."))
            return
        app = dialog.app

        def show():
            app.open_page("Cups")
            app.page("Cups").show_domestic(competition=key)

        dialog.reject()
        QTimer.singleShot(0, show)
