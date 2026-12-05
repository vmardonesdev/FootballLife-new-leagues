"""Confirmation and searchable batch selection for removable Domestic competitions."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QLabel, QTreeWidget, QTreeWidgetItem

from ..i18n import _
from ..ui import hint
from .cup_editors import CupConflict
from .. import qualification_data as Q, theme
from .leagues import RemoveLeaguesDialog


class RemoveCupsDialog(RemoveLeaguesDialog):
    def __init__(self, editor):
        self.editor = editor
        super().__init__(editor)
        self.setWindowTitle(_("Remove Cups"))
        self.setObjectName("adddialog")
        self.layout().insertWidget(0, QLabel(_("Remove Cups"), objectName="section"))
        self.search.setPlaceholderText(_("Find a cup or country..."))
        self.search.setAccessibleName(self.search.placeholderText())
        self.select_visible.setText(_("Select All"))
        self.select_visible.setToolTip(_("Select all removable cups, including cups hidden by the search."))
        picker = self.steps.widget(0).layout()
        picker.insertWidget(1, hint(_("Dependent Super Cups and eligible qualification changes are included in the review.")))
        picker.insertWidget(picker.count() - 1, hint(_("NC — National Cup   ·   LC — League Cup   ·   SC — Super Cup")))
        review = self.steps.widget(1).layout()
        self.details.hide()
        review.addWidget(QLabel(_("Competitions to remove"), objectName="section"))
        self.review_tree = QTreeWidget()
        self.review_tree.setHeaderLabels([_("Competition"), _("Type"), _("Included by")])
        self.review_tree.setColumnWidth(0, 345)
        self.review_tree.setColumnWidth(1, 55)
        self.review_tree.setUniformRowHeights(True)
        review.addWidget(self.review_tree, 1)
        review.addWidget(QLabel(_("Related changes"), objectName="section"))
        self.effects = QTreeWidget()
        self.effects.setHeaderLabels([_("League"), _("Current place"), _("New place"), _("Destination")])
        self.effects.setColumnWidth(0, 200)
        self.effects.setColumnWidth(1, 110)
        self.effects.setColumnWidth(2, 96)
        review.addWidget(self.effects)
        self.effects_note = hint("")
        review.addWidget(self.effects_note)
        self.reviewed = None
        self.picker_height = self.height()
        editor.artwork_changed.connect(self.sync_artwork)

    def build_tree(self):
        continents = {}
        for key, entry in self.editor.entries.items():
            if not self.editor.is_removable(entry):
                continue
            tree_item = self.editor.items[key]
            country_item = tree_item.parent()
            continent_item = country_item.parent()
            continent = continent_item.text(0)
            country = self.editor.order.country(entry.country)
            if continent not in continents:
                continents[continent] = self.heading(self.tree, continent)
                self.groups.append(continents[continent])
            address = (continent, country)
            if address not in self.country_items:
                group = self.heading(continents[continent], country_item.text(0))
                group.setIcon(0, country_item.icon(0))
                group.setData(0, Qt.UserRole, country)
                group.setToolTip(0, _("Select all removable cups in this country, including search-hidden cups."))
                self.country_items[address] = group
            item = QTreeWidgetItem(self.country_items[address], [entry.title, tree_item.text(1).partition(" · ")[0]])
            item.setData(0, Qt.UserRole, key)
            item.setToolTip(0, entry.title)
            item.setToolTip(1, tree_item.toolTip(1))
            item.setTextAlignment(1, Qt.AlignCenter)
            item.setIcon(0, tree_item.icon(0))
            item.setCheckState(0, Qt.Unchecked)
            self.league_rows[key] = item

    def sync_artwork(self):
        with QSignalBlocker(self.tree):
            for key, item in self.league_rows.items():
                source = self.editor.items.get(key)
                if source is not None:
                    item.setIcon(0, source.icon(0))
                    item.parent().setIcon(0, source.parent().icon(0))

    def showEvent(self, event):
        # Reuse the artwork already resolved by the Domestic selector. No parallel decoder.
        self.flags_requested = True
        super().showEvent(event)

    @staticmethod
    def selection_key(item):
        return item.data(0, Qt.UserRole)

    def filter(self, text):
        super().filter(text)
        self.empty.setText(_("No matching cups.") if self.groups else _("No removable cups."))

    def check_visible(self):
        self.selected.update(self.league_rows)
        self.update_selection()

    def update_selection(self):
        super().update_selection()
        hidden = sum(self.league_rows[key].isHidden() for key in self.selected)
        self.counter.setText(_("Selected cups: %(total)d  ·  Hidden by search: %(hidden)d")
                             % {"total": len(self.selected), "hidden": hidden})
        self.select_visible.setEnabled(len(self.selected) < len(self.league_rows))

    def show_step(self, widget):
        super().show_step(widget)
        if self.steps.currentIndex() == 0 and hasattr(self, "picker_height"):
            self.resize(self.width(), self.picker_height)

    def show_review(self):
        self.update_selection()
        self.review_tree.clear()
        self.effects.clear()
        problem = ""
        try:
            self.reviewed = self.editor.removal_plan(self.selected)
            keys, _changes, moves, cleanup = self.reviewed
        except CupConflict as exc:
            self.reviewed = None
            keys, moves, cleanup = self.selected, (), ()
            problem = str(exc)
        countries = {}
        for key, item in self.league_rows.items():
            if key not in keys:
                continue
            country = item.parent()
            label = country.text(0)
            if label not in countries:
                group = QTreeWidgetItem(self.review_tree, [label])
                group.setIcon(0, country.icon(0))
                countries[label] = group
            row = QTreeWidgetItem(countries[label], [item.text(0), item.text(1),
                                  _("Selected") if key in self.selected else _("Required dependency")])
            row.setIcon(0, item.icon(0))
        for country in countries.values():
            country.setText(2, _("1 cup") if country.childCount() == 1 else _("%d cups") % country.childCount())
        self.review_tree.expandAll()
        tree_height = min(270, max(110, 42 + 31 * (len(keys) + len(countries))))
        self.review_tree.setFixedHeight(tree_height)
        names = dict(Q.W.COMPETITIONS)
        for country, league, target, rank, preliminary in moves:
            destination = _(names.get(target, Q.B.concacaf.ACCESS_TARGETS.get(target, str(target)).replace("_", " ").title()))
            if preliminary:
                destination += " · " + _("Preliminary round")
            row = QTreeWidgetItem(self.effects, [f"{league} · {country}", _("Cup Winner"), _("Position %d") % rank,
                                                destination])
            row.setToolTip(0, row.text(0))
            row.setToolTip(3, destination)
        for host, league in cleanup:
            item = QTreeWidgetItem(self.effects, [league, _("Cup entry"), _("Cleared"),
                                                  _("National Cup · %s") % host])
            item.setToolTip(0, league)
            item.setToolTip(3, item.text(3))
        count_effects = len(moves) + len(cleanup)
        effect_height = min(128, 40 + 30 * count_effects) if count_effects else 0
        self.effects.setFixedHeight(effect_height)
        self.effects.setVisible(bool(count_effects))
        resolved = []
        if count := len(keys - self.selected):
            resolved.append(_("1 dependent Super Cup included.") if count == 1 else
                            _("%d dependent Super Cups included.") % count)
        if moves:
            resolved.append(_("1 qualification place reassigned.") if len(moves) == 1 else
                            _("%d qualification places reassigned.") % len(moves))
        if cleanup:
            resolved.append(_("Lower-division entries to the removed National Cups will be cleared."))
        self.effects_note.setText(problem or " ".join(resolved) or _("No dependent cups or qualification changes."))
        self.effects_note.setStyleSheet(f"color: {theme.DANGER};" if problem else "")
        self.effects_note.setToolTip(problem)
        self.summary.setText(_("You can undo these changes together after Apply."))
        self.confirm.setText(_("Remove %d Cups") % len(keys) if len(keys) != 1 else _("Remove Cup"))
        self.confirm.setEnabled(not problem and bool(keys))
        self.show_step(self.steps.widget(1))
        panel_height = 180 + tree_height + effect_height
        self.resize(self.width(), min(panel_height, int(self.screen().availableGeometry().height() * .88)))

    def accept(self):
        try:
            if self.reviewed is None or self.editor.removal_plan(self.selected) != self.reviewed:
                self.show_review()
                self.summary.setText(_("Removal details changed. Review the updated changes before confirming."))
                return
        except CupConflict:
            self.show_review()
            return
        super().accept()
