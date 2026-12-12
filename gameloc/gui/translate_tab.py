from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
                               QSpinBox, QSplitter, QTableView, QVBoxLayout, QWidget)

from ..core import ai
from ..core.rtl import render
from ..core.validate import check


def one_line(text, n=90):
    text = text.replace("\n", " ⏎ ")
    return text if len(text) <= n else text[:n] + "…"


class EntryModel(QAbstractTableModel):
    HEAD = ["Key", "Source", "Translation", "Status"]

    def __init__(self, state):
        super().__init__()
        self.state = state
        self.keys = []

    def set_keys(self, keys):
        self.beginResetModel()
        self.keys = keys
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.keys)

    def columnCount(self, parent=QModelIndex()):
        return len(self.HEAD)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.HEAD[section]

    def status(self, key):
        e = self.state.store.entries[key]
        if not e.get("fa"):
            return ""
        issues = check(e["src"], e["fa"])
        return "OK" if not issues else "⚠ %d" % len(issues)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        key = self.keys[index.row()]
        e = self.state.store.entries[key]
        c = index.column()
        if role == Qt.DisplayRole:
            return [one_line(key, 24), one_line(e["src"]), one_line(e.get("fa", "")), self.status(key)][c]
        if role == Qt.UserRole:
            return key
        if role == Qt.ForegroundRole and c == 3:
            s = self.status(key)
            return QColor("#b98282") if s.startswith("⚠") else QColor("#91a998") if s else None

    def row_changed(self, row):
        self.dataChanged.emit(self.index(row, 0), self.index(row, self.columnCount() - 1))


class TextDialog(QDialog):
    def __init__(self, title, label, text="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(560, 420)
        self.edit = QPlainTextEdit(text)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(label))
        lay.addWidget(self.edit)
        lay.addWidget(box)


class TranslateTab(QWidget):
    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.current = None
        self.model = EntryModel(state)

        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by key, source or translation…")
        self.only_todo = QCheckBox("Only untranslated")
        self.only_warn = QCheckBox("Only warnings")
        self.count = QLabel()
        top = QHBoxLayout()
        for w in (self.filter, self.only_todo, self.only_warn, self.count):
            top.addWidget(w)
        top.setStretch(0, 1)

        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.setColumnWidth(0, 120)
        self.table.setColumnWidth(1, 380)
        self.table.setColumnWidth(2, 380)
        self.table.horizontalHeader().setStretchLastSection(True)

        self.src_view = QPlainTextEdit()
        self.src_view.setReadOnly(True)
        self.fa_edit = QPlainTextEdit()
        self.fa_edit.setLayoutDirection(Qt.RightToLeft)
        self.fa_edit.setPlaceholderText("Plain Persian here. Joining and direction are done at build time.")
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.info = QLabel()
        self.info.setWordWrap(True)

        editors = QSplitter(Qt.Horizontal)
        for title, w in (("Source", self.src_view), ("Translation", self.fa_edit),
                         ("What the game receives", self.preview)):
            box = QWidget()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.addWidget(QLabel(title))
            lay.addWidget(w)
            editors.addWidget(box)
        bottom = QWidget()
        bl = QVBoxLayout(bottom)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(editors, 1)
        bl.addWidget(self.info)

        split = QSplitter(Qt.Vertical)
        split.addWidget(self.table)
        split.addWidget(bottom)
        split.setSizes([360, 260])

        self.batch_size = QSpinBox()
        self.batch_size.setRange(5, 300)
        self.batch_size.setValue(30)
        self.copy_btn = QPushButton("Copy AI batch")
        self.copy_btn.setProperty("variant", "primary")
        self.paste_btn = QPushButton("Paste AI result…")
        gloss = QPushButton("Glossary…")
        csv_out = QPushButton("Export CSV")
        csv_in = QPushButton("Import CSV")
        save = QPushButton("Save")
        save.setProperty("variant", "primary")
        buttons = QHBoxLayout()
        buttons.addWidget(QLabel("Batch size:"))
        buttons.addWidget(self.batch_size)
        for b in (self.copy_btn, self.paste_btn, gloss, csv_out, csv_in):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(save)

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(split, 1)
        lay.addLayout(buttons)

        self.autosave = QTimer(self)
        self.autosave.setSingleShot(True)
        self.autosave.setInterval(1500)
        self.autosave.timeout.connect(state.save_store)

        self.filter.textChanged.connect(self.refresh)
        self.only_todo.toggled.connect(self.refresh)
        self.only_warn.toggled.connect(self.refresh)
        self.table.selectionModel().currentRowChanged.connect(self.select)
        self.fa_edit.textChanged.connect(self.edited)
        self.copy_btn.clicked.connect(self.copy_batch)
        self.paste_btn.clicked.connect(self.paste_result)
        gloss.clicked.connect(self.edit_glossary)
        csv_out.clicked.connect(self.export_csv)
        csv_in.clicked.connect(self.import_csv)
        save.clicked.connect(self.save)
        state.store_changed.connect(self.refresh)
        self.refresh()

    # ---- list ----
    def refresh(self, *_):
        entries = self.state.store.entries
        q = self.filter.text().lower()
        keys = []
        for k, e in entries.items():
            fa = e.get("fa", "")
            if self.only_todo.isChecked() and fa:
                continue
            if self.only_warn.isChecked() and not check(e["src"], fa):
                continue
            if q and q not in k.lower() and q not in e["src"].lower() and q not in fa.lower():
                continue
            keys.append(k)
        self.model.set_keys(keys)
        done = sum(1 for e in entries.values() if e.get("fa"))
        self.count.setText("%d shown · %d/%d translated" % (len(keys), done, len(entries)))
        self.current = None
        self.src_view.clear()
        self.fa_edit.clear()
        self.preview.clear()

    def select(self, index, _prev=None):
        if not index.isValid():
            return
        self.current = self.model.keys[index.row()]
        e = self.state.store.entries[self.current]
        self.src_view.setPlainText(e["src"])
        self.fa_edit.blockSignals(True)
        self.fa_edit.setPlainText(e.get("fa", ""))
        self.fa_edit.blockSignals(False)
        self.update_preview()

    def edited(self):
        if self.current is None:
            return
        self.state.store.set_fa(self.current, self.fa_edit.toPlainText())
        row = self.table.currentIndex().row()
        if row >= 0:
            self.model.row_changed(row)
        self.update_preview()
        self.autosave.start()

    def update_preview(self):
        e = self.state.store.entries[self.current]
        p = self.state.profile
        mode = p.mode_for(e.get("id") or None, e.get("type") if e.get("type") != "" else None)
        fa = e.get("fa", "")
        self.preview.setPlainText(render(fa, mode, p.width, p.strip_pattern) if fa else "")
        issues = check(e["src"], fa)
        ctx = ("Speaker: %s · " % e["ctx"]) if e.get("ctx") else ""
        self.info.setText("%sMode: %s%s" % (ctx, mode, ("  ·  ⚠ " + "; ".join(issues)) if issues else ""))

    # ---- AI loop ----
    def copy_batch(self):
        items = self.state.store.batch(self.batch_size.value())
        if not items:
            QMessageBox.information(self, "AI batch", "Everything is translated.")
            return
        prompt = ai.build_prompt(items, self.state.store.meta.get("glossary", ""))
        QGuiApplication.clipboard().setText(prompt)
        self.count.setText("Copied %d texts. Paste the answer with 'Paste AI result…'" % len(items))

    def paste_result(self):
        dlg = TextDialog("AI result", "Paste the JSON answer:", parent=self)
        if not dlg.exec():
            return
        try:
            pairs = ai.parse_result(dlg.edit.toPlainText())
        except ValueError as e:
            QMessageBox.warning(self, "AI result", str(e))
            return
        updated, unknown = self.state.store.import_pairs(pairs)
        self.state.save_store()
        self.refresh()
        msg = "%d translations imported." % updated
        if unknown:
            msg += "\n%d unknown keys ignored." % len(unknown)
        QMessageBox.information(self, "AI result", msg + "\nCheck rows marked ⚠.")

    def edit_glossary(self):
        dlg = TextDialog("Glossary", "One per line, e.g.  Iron = آهن",
                         self.state.store.meta.get("glossary", ""), self)
        if dlg.exec():
            self.state.store.meta["glossary"] = dlg.edit.toPlainText()
            self.state.save_store()

    # ---- files ----
    def export_csv(self):
        p, _ = QFileDialog.getSaveFileName(self, "Export CSV", "translations.csv", "CSV (*.csv)")
        if p:
            self.state.store.export_csv(p)

    def import_csv(self):
        p, _ = QFileDialog.getOpenFileName(self, "Import CSV", "", "CSV (*.csv)")
        if p:
            updated, unknown = self.state.store.import_csv(p)
            self.state.save_store()
            self.refresh()
            QMessageBox.information(self, "CSV", "%d imported, %d unknown keys." % (updated, len(unknown)))

    def save(self):
        try:
            self.state.save_store()
        except ValueError:
            QMessageBox.information(self, "Save", "Set a translations file on the Project tab first.")
