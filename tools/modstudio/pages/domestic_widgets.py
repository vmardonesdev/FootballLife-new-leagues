"""Controls and planner presentation for the Domestic workspace."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDialogButtonBox, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QRadioButton, QToolButton,
                               QVBoxLayout, QWidget)

from ..country_picker import CountryChoice, CountryPicker
from ..i18n import _
from ..month_day import MonthDayEdit, YEAR_START
from ..pickers import country_text, search_text
from ..ui import hint
from .builder import Dialog, PictureField


FORMATS = (("flexible", "Flexible Knockout", "All selected clubs enter together. The bracket allocates any byes."),
           ("staggered", "Staggered Knockout", "Divisions can enter in different rounds. Earlier winners and byes carry forward."),
           ("groups", "Groups + Knockout", "Clubs play a round robin. The configured finishers enter the knockout."))


def round_name(index, count, ties):
    if index == count - 1:
        return _("Final")
    if index == count - 2 and ties == 2:
        return _("Semifinals")
    if index == count - 3 and ties == 4:
        return _("Quarterfinals")
    return _("Round %d") % (index + 1)


class FormatSketch(QWidget):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        self.setFixedSize(58, 36)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        if self.mode == "groups":
            for y in (5, 21):
                p.drawRect(3, y, 13, 9)
                p.drawLine(17, y + 4, 28, y + 4)
        else:
            for y in (4, 12, 23, 31):
                p.drawLine(4, y, 16, y)
            p.drawLine(16, 4, 16, 12)
            p.drawLine(16, 23, 16, 31)
            p.drawLine(16, 8, 28, 8)
            p.drawLine(16, 27, 28, 27)
            if self.mode == "staggered":
                p.drawLine(22, 18, 28, 18)
        p.drawLine(28, 8, 28, 27)
        p.drawLine(28, 18, 45, 18)
        p.drawEllipse(45, 15, 6, 6)


class FormatPicker(QWidget):
    changed = Signal(str)

    def __init__(self, current):
        super().__init__()
        self.choices = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        group = QButtonGroup(self)
        for key, title, description in FORMATS:
            line = QHBoxLayout()
            line.addWidget(FormatSketch(key))
            copy = QVBoxLayout()
            button = QRadioButton(_(title), checked=key == current)
            group.addButton(button)
            self.choices[key] = button
            copy.addWidget(button)
            label = hint(_(description))
            label.setWordWrap(True)
            copy.addWidget(label)
            line.addLayout(copy, 1)
            layout.addLayout(line)
            button.toggled.connect(lambda selected, k=key: self.changed.emit(k) if selected else None)

    def currentData(self):
        return next(key for key, button in self.choices.items() if button.isChecked())

    def currentText(self):
        return self.choices[self.currentData()].text()


class CupDate(QWidget):
    changed = Signal()
    year = YEAR_START
    auto = year.addDays(-1)

    def __init__(self, day):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.edit = MonthDayEdit(-1 if day is None else day, first=-1)
        self.edit.setSpecialValueText(_("Automatic"))
        self.edit.dateChanged.connect(self.changed)
        layout.addWidget(self.edit, 1)
        clear = QToolButton(text="×")
        clear.setAccessibleName(_("Use automatic date"))
        clear.setToolTip(_("Use automatic date"))
        clear.clicked.connect(lambda: self.edit.setDate(self.auto))
        layout.addWidget(clear)

    def day(self):
        date = self.edit.date()
        return None if date == self.auto else self.edit.day()

    def suggest(self, day):
        date = None if day is None else self.edit.locale().toString(self.year.addDays(day % 365), self.edit.displayFormat())
        text = _("Auto · %s") % date if date else _("Automatic")
        if self.edit.specialValueText() != text:
            self.edit.setSpecialValueText(text)
            self.edit.setToolTip(_("Suggested date · %s") % date if date else _("Automatic date"))

class AddCupDialog(Dialog):
    def __init__(self, editor, catalog):
        super().__init__(editor, "Add Cup")
        self.editor = editor
        self.catalog = catalog
        self.setObjectName("adddialog")
        title = QLabel(_("Add Cup"))
        title.setObjectName("bigtitle")
        self.v.insertWidget(0, title)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.country = CountryPicker(_("Country"), editor.project)
        self.country.set_countries([CountryChoice(name, _(name), name, aliases=country_text(name))
                                    for name in catalog],
                                   editor._active.country if editor._active else None)
        self.form.addRow(_("Country"), self.country)
        self.kind = QComboBox()
        self.form.addRow(_("Competition type"), self.kind)
        self.host = QComboBox()
        self.form.addRow(_("Division"), self.host)
        self.name = QLineEdit()
        self.form.addRow(_("Name"), self.name)
        self.logo = PictureField(None, 40, compact=True, project=editor.project)
        self.form.addRow(_("Logo"), self.logo)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Ok).setText(_("Add Cup"))
        self.buttons.button(QDialogButtonBox.Ok).setObjectName("primary")
        self.add_buttons(self.buttons)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self.country.currentIndexChanged.connect(self.fill_types)
        self.kind.currentIndexChanged.connect(self.fill_hosts)
        self.host.currentIndexChanged.connect(self.refresh_name)
        self.name.textChanged.connect(self.refresh_name)
        self.fill_types()
        self.fit()

    def fill_types(self, *_args):
        self.options = self.catalog.get(self.country.currentData(), {})
        self.kind.clear()
        for code in ("legacy:national", "legacy:league", "legacy:super", "advanced:national", "advanced:league"):
            if code in self.options:
                family, kind = code.split(":")
                name = {"national": "National Cup", "league": "League Cup", "super": "Super Cup"}[kind]
                self.kind.addItem(_("%s (advanced)") % _(name) if family == "advanced" else _(name), code)
        self.fill_hosts()

    def fill_hosts(self, *_args):
        self.host.clear()
        for key, label in sorted(self.options.get(self.kind.currentData(), ()), key=lambda item: search_text(item[1])):
            self.host.addItem(label, key)
        self.host.setEnabled(self.host.count() > 1)
        self.refresh_name()

    def refresh_name(self, *_args):
        host = self.host.currentData()
        default = ""
        if host:
            family, kind = self.kind.currentData().split(":")
            default = (self.editor.legacy_name(tuple(host)) if family == "legacy" else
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
        for i, (title, body) in enumerate(stages):
            if i:
                arrow = QLabel("↓", alignment=Qt.AlignLeft)
                arrow.setContentsMargins(16, 0, 0, 0)
                arrow.setFixedHeight(16)
                self.rows.addWidget(arrow)
            panel = QFrame()
            panel.setObjectName("card")
            layout = QHBoxLayout(panel)
            layout.setContentsMargins(8, 5, 8, 5)
            layout.setSpacing(8)
            label = QLabel(title)
            label.setObjectName("eyebrow")
            label.setWordWrap(True)
            label.setFixedWidth(88)
            layout.addWidget(label)
            detail = hint(body)
            detail.setWordWrap(True)
            layout.addWidget(detail, 1)
            self.rows.addWidget(panel)
