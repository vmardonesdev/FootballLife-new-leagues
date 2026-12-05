"""Controls and planner presentation for the Domestic workspace."""

from PySide6.QtCore import QSize, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPalette
from shiboken6 import isValid
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialogButtonBox, QFormLayout, QGridLayout,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QRadioButton, QSpinBox, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolButton,
                               QVBoxLayout, QWidget)

from ..country_picker import CountryChoice, CountryPicker
from ..i18n import _
from ..month_day import MonthDayEdit, YEAR_START
from ..pickers import country_text, search_text
from .. import league_artwork, theme
from ..ui import card, hint
from .builder import Dialog, PictureField
from domestic_groups import MAX_GROUP_ENTRANTS
from domestic_knockout import MAX_CLUBS


def format_capacity(mode):
    return MAX_GROUP_ENTRANTS if mode == "groups" else MAX_CLUBS


FORMATS = (("flexible", "Flexible Knockout", "All selected clubs enter together. The bracket allocates any byes."),
           ("staggered", "Staggered Knockout", "Divisions can enter in different rounds. Earlier winners and byes carry forward."),
           ("groups", "Groups + Knockout", "Clubs play a round robin. The configured finishers enter the knockout."))


def round_name(index, rounds):
    stage = rounds[index]
    remaining = len(rounds) - index
    if remaining == 1:
        return _("Final")
    size = stage["entrants"]
    if not stage["byes"] and size == 1 << remaining and not any(r.get("incoming") for r in rounds[index + 1:]):
        return {2: _("Semi-finals"), 3: _("Quarter-finals")}.get(remaining, _("Round of %d") % size)
    return _("Round %d") % (index + 1)


class FormatPicker(QWidget):
    changed = Signal(str)

    def __init__(self, current, options=FORMATS):
        super().__init__()
        self.choices = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        group = QButtonGroup(self)
        for key, title, description in options:
            panel = QFrame(objectName="bluecard" if key == current else "card")
            copy = QVBoxLayout(panel)
            copy.setContentsMargins(9, 5, 9, 5)
            copy.setSpacing(2)
            button = QRadioButton(_(title), checked=key == current)
            group.addButton(button)
            self.choices[key] = button
            copy.addWidget(button)
            label = hint(_(description))
            label.setWordWrap(True)
            copy.addWidget(label)
            if options is FORMATS:
                copy.addWidget(hint(_("Offline ceiling · %d clubs") % format_capacity(key)))
            layout.addWidget(panel)
            button.toggled.connect(lambda selected, card=panel: self.highlight(card, selected))
            button.toggled.connect(lambda selected, k=key: self.changed.emit(k) if selected else None)

    @staticmethod
    def highlight(panel, selected):
        panel.setObjectName("bluecard" if selected else "card")
        theme.repolish(panel)

    def currentData(self):
        return next(key for key, button in self.choices.items() if button.isChecked())

    def currentText(self):
        return self.choices[self.currentData()].text()


def choice(values, selected):
    box = QComboBox()
    for value, label in values:
        box.addItem(label, value)
    box.setCurrentIndex(box.findData(selected))
    if box.count() > 7:
        bound_popup(box)
    return box


def bound_popup(box, rows=7):
    box.setMaxVisibleItems(rows)
    box.setStyleSheet("QComboBox { combobox-popup: 0; }")


BEST_PLACED_HELP = ("Selects the highest-placed teams from last season that remain in this division. "
                    "If previous standings are unavailable, use All Teams instead.")


class ClubSelection(QWidget):
    changed = Signal()

    def __init__(self, maximum, count):
        super().__init__()
        self.mode = choice(((0, _("All Teams")), (1, _("Best Placed Teams"))), int(bool(count)))
        self.number = QSpinBox(minimum=1, maximum=maximum, value=count or 1)
        self.number.setMaximumWidth(65)
        self.number.setAccessibleName(_("Best placed club count"))
        self.number.setToolTip(_(BEST_PLACED_HELP))
        self.mode.setItemData(1, _(BEST_PLACED_HELP), Qt.ToolTipRole)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        layout.addWidget(self.mode)
        layout.addWidget(self.number)
        self.setValue(count)
        self.mode.currentIndexChanged.connect(self.mode_changed)
        self.number.valueChanged.connect(self.changed)

    def mode_changed(self):
        self.number.setVisible(bool(self.mode.currentData()))
        self.changed.emit()

    def value(self):
        return self.number.value() if self.mode.currentData() else 0

    def setValue(self, count):
        with QSignalBlocker(self.mode), QSignalBlocker(self.number):
            self.mode.setCurrentIndex(self.mode.findData(int(bool(count))))
            self.number.setVisible(bool(count))
            if count:
                self.number.setValue(count)
        self.changed.emit()


class CupDate(QWidget):
    changed = Signal()
    year = YEAR_START
    auto = year.addDays(-1)

    def __init__(self, day):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(5)
        self.edit = MonthDayEdit(-1 if day is None else day, first=-1)
        self.edit.setSpecialValueText("—")
        self.edit.dateChanged.connect(self.date_changed)
        self.status = hint("")
        self.status.setFixedWidth(44)
        layout.addWidget(self.status)
        self.edit.setMaximumWidth(100)
        layout.addWidget(self.edit)
        self.reset = QToolButton()
        self.reset.setIcon(self.style().standardIcon(QStyle.SP_BrowserReload))
        self.reset.setAccessibleName(_("Restore automatic date"))
        self.reset.setToolTip(_("Clear this manual override and use an automatic date"))
        self.reset.clicked.connect(lambda: self.edit.setDate(self.auto))
        layout.addWidget(self.reset)
        layout.addStretch()
        self.date_changed()

    def day(self):
        date = self.edit.date()
        return None if date == self.auto else self.edit.day()

    def date_changed(self):
        automatic = self.day() is None
        self.status.setText(_("Auto") if automatic else _("Manual"))
        self.reset.setEnabled(not automatic)
        self.changed.emit()

    def suggest(self, day):
        date = None if day is None else self.edit.locale().toString(self.year.addDays(day % 365), self.edit.displayFormat())
        text = date or "—"
        if self.edit.specialValueText() != text:
            self.edit.setSpecialValueText(text)
            self.edit.setToolTip(_("Estimated date · %s") % date
                                 if date else _("Automatic date"))

class RoundRuleEditor(QWidget):
    changed = Signal()

    def __init__(self, rule):
        super().__init__()
        self.legs = choice(((1, _("Single leg")), (2, _("Two legs"))), rule["legs"])
        self.venue = choice((("home_away", _("First team hosts")), ("away_home", _("Second team hosts")),
                             ("neutral", _("Neutral venue"))), rule["venue"])
        self.venue.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.method = choice((("extra", _("Extra time & penalties")), ("direct", _("Direct penalties"))), "extra")
        if not rule["penalties"]:
            label = _("Unsupported: extra time only") if rule["extra_time"] else _("Unsupported: no tie-break")
            self.method.addItem(label, "unsupported")
            self.method.model().item(self.method.count() - 1).setEnabled(False)
        self.venue_label = QLabel()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(5)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(3)
        for column, (title, control) in enumerate(((QLabel(_("Match format")), self.legs), (self.venue_label, self.venue),
                                                  (QLabel(_("Tie-break method")), self.method))):
            title.setBuddy(control)
            grid.addWidget(title, 0, column)
            grid.addWidget(control, 1, column)
        grid.setColumnStretch(3, 1)
        outer.addLayout(grid)
        self.help = hint("")
        outer.addWidget(self.help)
        self.set_rule(rule)
        for control in (self.legs, self.venue, self.method):
            control.currentIndexChanged.connect(self.updated)

    def set_rule(self, rule):
        self.previous_extra = rule["extra_time"]
        method = ("extra" if rule["extra_time"] else "direct") if rule["penalties"] else "unsupported"
        with QSignalBlocker(self):
            self.legs.setCurrentIndex(self.legs.findData(rule["legs"]))
            self.venue.setCurrentIndex(self.venue.findData(rule["venue"]))
            self.method.setCurrentIndex(self.method.findData(method))
            self.updated()

    def rule(self):
        method = self.method.currentData()
        return {"legs": self.legs.currentData(), "venue": self.venue.currentData(),
                "extra_time": self.previous_extra if method == "unsupported" else method == "extra",
                "penalties": method != "unsupported"}

    def updated(self, *_args):
        two = self.legs.currentData() == 2
        self.venue_label.setText(_("Home-leg order") if two else _("Match venue"))
        self.venue.setItemText(0, _("First team hosts leg 1") if two else _("First team hosts"))
        self.venue.setItemText(1, _("Second team hosts leg 1") if two else _("Second team hosts"))
        if self.venue.currentData() == "neutral":
            order = _("Both legs use neutral venues.") if two else _("The match uses a neutral venue.")
        elif self.venue.currentData() == "home_away":
            order = _("First team hosts leg 1. Second team hosts the return.") if two else _("First team in the pairing hosts.")
        else:
            order = _("Second team hosts leg 1. First team hosts the return.") if two else _("Second team in the pairing hosts.")
        tied = _("If aggregate scores are level after the return leg") if two else _("If the match is drawn after regulation")
        method = self.method.currentData()
        resolution = (_("Choose a supported tie-break method to fix the saved rules.") if method == "unsupported" else
                      _("%s, %s.") % (tied, _("play extra time, then use penalties if still level") if method == "extra"
                                      else _("go straight to penalties")))
        self.help.setText(f"{order} {resolution}")
        self.changed.emit()


def facts_grid(titles, columns=2):
    panel = QWidget()
    grid = QGridLayout(panel)
    grid.setContentsMargins(0, 1, 0, 2)
    grid.setHorizontalSpacing(12)
    grid.setVerticalSpacing(5)
    values = []
    for index, title in enumerate(titles):
        row, column = divmod(index, columns)
        caption = hint(_(title))
        value = QLabel("—", objectName="cardtitle")
        grid.addWidget(caption, row * 2, column)
        grid.addWidget(value, row * 2 + 1, column)
        grid.setColumnStretch(column, 1)
        values.append(value)
    return panel, values


DIVISION_DETAIL = Qt.UserRole + 1


class AssociatedDivisionDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        size.setHeight(max(45, option.fontMetrics.height() * 2 + 9))
        return size

    def paint(self, painter, option, index):
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        name, icon = item.text, QIcon(index.data(Qt.DecorationRole) or QIcon())
        item.text, item.icon = "", QIcon()
        self.parent().style().drawControl(QStyle.CE_ItemViewItem, item, painter, item.widget)
        portrait = option.rect.adjusted(7, 0, 0, 0)
        portrait.setWidth(30)
        pixmap = icon.pixmap(QSize(30, 30))
        painter.drawPixmap(portrait.center() - pixmap.rect().center(), pixmap)
        painter.save()
        text = option.rect.adjusted(45, 3, -7, -3)
        selected = bool(option.state & QStyle.State_Selected)
        painter.setPen(item.palette.color(QPalette.HighlightedText if selected else QPalette.Text))
        fm = option.fontMetrics
        painter.drawText(text, Qt.AlignLeft | Qt.AlignTop, fm.elidedText(name, Qt.ElideRight, text.width()))
        text.adjust(0, fm.height() + 1, 0, 0)
        if not selected:
            painter.setPen(QColor(theme.DIM))
        painter.drawText(text, Qt.AlignLeft | Qt.AlignTop,
                         fm.elidedText(index.data(DIVISION_DETAIL) or "", Qt.ElideRight, text.width()))
        painter.restore()


class FormatSwitchDialog(Dialog):
    def __init__(self, parent, competition, advanced):
        title = "Switch to Advanced format?" if advanced else "Restore Classic format?"
        super().__init__(parent, title)
        self.setObjectName("adddialog")
        self.form.addRow(QLabel(_(title), objectName="section"))
        self.form.addRow(QLabel(competition, objectName="cardtitle", textFormat=Qt.PlainText, wordWrap=True))
        self.form.addRow(hint(_("Keeps the competition identity, name, logo and qualification references.")))
        if advanced:
            self.form.addRow(hint(_("Review the proposed divisions, round rules and dates in the Advanced plan. The retained Classic configuration can be restored later.")))
            self.form.addRow(QLabel(_("Planning only · Build is blocked while Advanced is enabled."), objectName="section"))
        else:
            self.form.addRow(hint(_("Reinstates the retained Classic participants, rules and dates. Applying this change discards this cup's Advanced plan, including custom groups, draw settings and dates.")))
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        confirm = buttons.button(QDialogButtonBox.Ok)
        confirm.setText(_("Switch to Advanced") if advanced else _("Restore Classic"))
        confirm.setObjectName("primary")
        confirm.setAutoDefault(False)
        buttons.button(QDialogButtonBox.Cancel).setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.add_buttons(buttons)
        self.body.setMaximumWidth(470)
        self.setMinimumWidth(440)
        self.fit()


class AddCupDialog(Dialog):
    TYPES = (("national", "National Cup", "Primary domestic cup."),
             ("league", "League Cup", "Additional cup for domestic divisions."),
             ("super", "Super Cup", "Classic match between the league champion and cup winner."))
    def __init__(self, editor, catalog):
        super().__init__(editor, "Add Cup")
        self.editor = editor
        self.catalog = catalog
        self.setObjectName("adddialog")
        title = QLabel(_("Add Cup"))
        title.setObjectName("section")
        self.v.insertWidget(0, title)
        details = self.section("Competition details")
        self.name = QLineEdit()
        details.addRow(_("Name"), self.name)
        self.logo = PictureField(None, 40, compact=True, project=editor.project)
        details.addRow(_("Optional logo"), self.logo)
        self.setup_form = self.section("Competition setup")
        self.country = CountryPicker(_("Country"), editor.project)
        self.country.set_countries([CountryChoice(name, _(name), name, aliases=country_text(name))
                                    for name in catalog],
                                   editor._active.country if editor._active else None)
        self.setup_form.addRow(_("Country"), self.country)
        self.types = QButtonGroup(self)
        self.type_options = {}
        self.type_notes = {}
        for kind, title, _description in self.TYPES:
            panel = QFrame(objectName="card")
            layout = QVBoxLayout(panel)
            layout.setContentsMargins(10, 5, 10, 5)
            layout.setSpacing(2)
            button = QRadioButton(_(title))
            note = hint("")
            layout.addWidget(button)
            layout.addWidget(note)
            self.types.addButton(button)
            self.type_options[kind], self.type_notes[kind] = button, note
            self.setup_form.addRow(panel)
        self.format_mode = QComboBox()
        self.setup_form.addRow(_("Format mode"), self.format_mode)
        self.host = QComboBox(iconSize=QSize(20, 20))
        self.host.setItemDelegate(AssociatedDivisionDelegate(self.host))
        bound_popup(self.host, 5)
        self.setup_form.addRow(_("Associated division"), self.host)
        self.format_help = hint("")
        self.setup_form.addRow(self.format_help)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText(_("Add Cup"))
        self.buttons.button(QDialogButtonBox.Ok).setObjectName("primary")
        self.add_buttons(self.buttons)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.country.currentIndexChanged.connect(self.fill_types)
        self.types.buttonClicked.connect(self.fill_modes)
        self.format_mode.currentIndexChanged.connect(self.fill_hosts)
        self.host.currentIndexChanged.connect(self.refresh_name)
        self.name.textChanged.connect(self.refresh_name)
        self.fill_types()
        self.fit()
        self.setMinimumWidth(520)

    def section(self, title):
        panel = QFrame(objectName="card")
        form = QFormLayout(panel)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setContentsMargins(10, 6, 10, 8)
        form.setVerticalSpacing(5)
        form.addRow(QLabel(_(title), objectName="section"))
        self.form.addRow(panel)
        return form

    def fill_types(self, *_args):
        self.options = self.catalog.get(self.country.currentData(), {})
        self.types.setExclusive(False)
        for kind, _title, description in self.TYPES:
            button = self.type_options[kind]
            available = any(f"{family}:{kind}" in self.options for family in ("legacy", "advanced"))
            button.setChecked(False)
            button.setEnabled(available)
            self.type_notes[kind].setText(_(description) if available else
                                          self.editor.creation_unavailable(self.country.currentData(), kind))
        self.types.setExclusive(True)
        first = next((button for button in self.type_options.values() if button.isEnabled()), None)
        if first is not None:
            first.setChecked(True)
        self.fill_modes()

    def selected_kind(self):
        return next((kind for kind, button in self.type_options.items() if button.isChecked()), None)

    def fill_modes(self, *_args):
        kind = self.selected_kind()
        with QSignalBlocker(self.format_mode):
            self.format_mode.clear()
            for family, title in (("advanced", "Advanced format"), ("legacy", "Classic format")):
                if f"{family}:{kind}" in self.options:
                    self.format_mode.addItem(_(title), f"{family}:{kind}")
        self.setup_form.setRowVisible(self.format_mode, self.format_mode.count() > 1)
        self.fill_hosts()

    def fill_hosts(self, *_args):
        self.route = self.format_mode.currentData() or ""
        self.format_help.setText(
            _("Advanced · Customize participants, rounds, groups, rules and scheduling. Football Life 2027 only. Planning only; Build is disabled.")
            if self.route.startswith("advanced:") else
            _("Classic · Uses the existing cup system and its supported restrictions.") if self.route else "")
        divisions = {division.source: division for division in self.editor.divisions}
        hosts = []
        for key, label in self.options.get(self.route, ()):
            source = key if self.route.startswith("advanced:") else ("original" if key[0] == "game" else "added", key[1])
            hosts.append((key, label, divisions.get(source)))
        hosts.sort(key=lambda item: self.editor.division_rank(item[2]) if item[2] else
                   (float("inf"), search_text(item[1]), "", str(item[0])))
        self.host_divisions = [division for _key, _label, division in hosts]
        with QSignalBlocker(self.host):
            self.host.clear()
            for key, label, division in hosts:
                details = []
                if division and division.tier:
                    details.append(_("D%d") % division.tier)
                if division and division.clubs:
                    details.append(_("%d clubs") % division.clubs)
                self.host.addItem(label, key)
                self.host.setItemData(self.host.count() - 1, " · ".join(details), DIVISION_DETAIL)
        show_host = not self.route.startswith("advanced:national") and self.host.count() > 1
        self.setup_form.setRowVisible(self.host, show_host)
        self.refresh_host_artwork()
        if show_host:
            self.host.setToolTip(
                _("Sets the associated division and initial selection. Advanced participants can be changed separately.")
                if self.route.startswith("advanced:") else _("This division anchors the Classic cup in Builder."))
            if self.route.startswith("advanced:"):
                self.format_help.setText(self.format_help.text() + " " +
                                         _("The associated division sets the initial selection. Edit participants separately."))
            game = getattr(self.editor.project.app, "game", None)
            stock = league_artwork.for_game(game)
            if stock:
                stock.request(game, {division.cid for division in self.host_divisions if division and division.cid},
                              self, self.refresh_host_artwork)
        self.refresh_name()

    def refresh_host_artwork(self):
        if not isValid(self):
            return
        game = getattr(self.editor.project.app, "game", None)
        stock = league_artwork.for_game(game)
        for index, division in enumerate(self.host_divisions):
            if division:
                art = self.editor.artwork(division.logo, division.cid, 30, stock, then=self.refresh_host_artwork)
                self.host.setItemIcon(index, QIcon(art) if art is not None else QIcon())

    def refresh_name(self, *_args):
        host = self.host.currentData()
        default = ""
        if host:
            family, kind = self.route.split(":")
            default = (next((cup.title for cup in self.editor._legacy if cup.key == tuple(host)),
                            self.editor.legacy_name(tuple(host))) if family == "legacy" else
                       _("%s %s") % (self.country.currentText(), _("Cup" if kind == "national" else "League Cup")))
        self.name.setPlaceholderText(default)
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(host is not None and bool(self.name.text().strip() or self.name.placeholderText()))


class CupFlow(QWidget):
    """One row per planner stage, independent of the number of fixtures."""

    def __init__(self):
        super().__init__()
        self.rows = QVBoxLayout(self)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(2)
        self.signature = None

    def render(self, stages):
        signature = tuple(stages)
        if signature == self.signature:
            return
        self.signature = signature
        while self.rows.count():
            self.rows.takeAt(0).widget().deleteLater()
        for i, (title, body, *notes) in enumerate(stages):
            if i:
                connector = QFrame()
                connector.setFixedSize(1, 8)
                connector.setStyleSheet(f"background: {theme.ACCENT};")
                self.rows.addWidget(connector, 0, Qt.AlignHCenter)
            panel = QFrame()
            terminal = title in (_("Final"), _("Champion"))
            panel.setObjectName("okcard" if title == _("Champion") else "bluecard" if terminal else "continentalStage")
            if not terminal:
                panel.setStyleSheet(f"QFrame#continentalStage {{ border: 1px solid {theme.BORDER}; "
                                    f"border-radius: 4px; background: {theme.PANEL2}; }}")
            panel.setMaximumWidth(278)
            panel.setMinimumWidth(148)
            layout = QVBoxLayout(panel)
            layout.setContentsMargins(8, 3, 8, 3)
            layout.setSpacing(1)
            label = QLabel(title, alignment=Qt.AlignCenter)
            label.setObjectName("section")
            label.setWordWrap(True)
            layout.addWidget(label)
            detail = hint(body)
            detail.setWordWrap(True)
            detail.setAlignment(Qt.AlignCenter)
            layout.addWidget(detail)
            for note in notes:
                line = QLabel(note, alignment=Qt.AlignCenter, wordWrap=True, objectName="section_o")
                line.setTextFormat(Qt.PlainText)
                layout.addWidget(line)
            wrap = QWidget()
            holder = QHBoxLayout(wrap)
            holder.setContentsMargins(0, 0, 0, 0)
            holder.addStretch(1)
            holder.addWidget(panel, 5)
            holder.addStretch(1)
            self.rows.addWidget(wrap)


class CupMetrics(QWidget):
    def __init__(self):
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.cards = []
        for i, label in enumerate(("Participants", "Fixtures", "Knockout rounds", "Matchdays")):
            tile = card("—", _(label))
            tile.layout().setContentsMargins(10, 5, 10, 5)
            tile.layout().setSpacing(0)
            tile.label.setWordWrap(True)
            self.cards.append(tile)
            layout.addWidget(tile, i // 2, i % 2)

    def show_values(self, values):
        for tile, value in zip(self.cards, values):
            tile.value.setText("—" if value is None else str(value))
