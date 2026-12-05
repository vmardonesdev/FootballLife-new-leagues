"""Confirmation and searchable batch selection for removable Domestic competitions."""

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QLabel, QTreeWidgetItem

from ..i18n import _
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
            item = QTreeWidgetItem(self.country_items[address], [entry.title, tree_item.text(1)])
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

    def show_review(self):
        problem = self.editor.removal_problem(self.selected)
        self.summary.setText(problem or _("Stage removal of %d cups? Apply commits the affected Domestic drafts together.") %
                             len(self.selected))
        self.details.setPlainText("\n".join(f"{item.text(0)} · {item.parent().text(0)}"
                                            for key, item in self.league_rows.items() if key in self.selected))
        self.confirm.setEnabled(not problem and bool(self.selected))
        self.show_step(self.steps.widget(1))
