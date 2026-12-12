from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..core import search
from .tasks import Task
from .widgets import PathPicker


class SearchTab(QWidget):
    """Find any string in the dumps and edit it in place (.bak copy is kept)."""

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.hits = []
        self.folder = PathPicker("dir")
        self.folder.setText(state.project.dump_dir)
        state.project_changed.connect(lambda: self.folder.text() or self.folder.setText(state.project.dump_dir))
        self.query = QLineEdit()
        self.query.setPlaceholderText("Text to find…")
        self.exact = QCheckBox("Exact")
        self.case = QCheckBox("Match case")
        go = QPushButton("Search")
        go.setProperty("variant", "primary")
        row = QHBoxLayout()
        for w in (self.query, self.exact, self.case, go):
            row.addWidget(w)
        row.setStretch(0, 1)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["File", "Field", "Value"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 300)
        self.table.setColumnWidth(1, 260)
        self.editor = QPlainTextEdit()
        save = QPushButton("Save this value")
        save.setProperty("variant", "primary")
        self.status = QLabel()
        self.bar = QProgressBar()

        split = QSplitter(Qt.Vertical)
        split.addWidget(self.table)
        split.addWidget(self.editor)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Folder with JSON dumps (works on its own, no project needed):"))
        lay.addWidget(self.folder)
        lay.addLayout(row)
        lay.addWidget(self.bar)
        lay.addWidget(split, 1)
        lay.addWidget(save)
        lay.addWidget(self.status)

        go.clicked.connect(self.run)
        self.query.returnPressed.connect(self.run)
        self.table.itemSelectionChanged.connect(self.show_value)
        save.clicked.connect(self.save)

    def run(self):
        folder, q = self.folder.text() or self.state.project.dump_dir, self.query.text()
        if not folder or not q:
            self.status.setText("Choose a folder and type something to find.")
            return
        exact, case = self.exact.isChecked(), self.case.isChecked()
        self.task = Task(lambda cb: search.search(folder, q, exact, case, progress=cb), self)
        self.task.progress.connect(lambda i, n: (self.bar.setMaximum(max(n, 1)), self.bar.setValue(i)))
        self.task.done.connect(self.show_hits)
        self.task.failed.connect(lambda m: QMessageBox.critical(self, "Search failed", m))
        self.task.start()

    def show_hits(self, result):
        self.hits, bad = result
        self.table.setRowCount(len(self.hits))
        for r, h in enumerate(self.hits):
            name = h.file.replace("\\", "/").rsplit("/", 1)[-1]
            for c, text in enumerate((name, ".".join(map(str, h.keys)), h.value.replace("\n", " ⏎ ")[:150])):
                self.table.setItem(r, c, QTableWidgetItem(text))
        self.status.setText("%d results, %d unreadable files" % (len(self.hits), bad))

    def show_value(self):
        r = self.table.currentRow()
        if 0 <= r < len(self.hits):
            self.editor.setPlainText(self.hits[r].value)
            self.status.setText(self.hits[r].file)

    def save(self):
        r = self.table.currentRow()
        if not (0 <= r < len(self.hits)):
            return
        try:
            search.replace_value(self.hits[r], self.editor.toPlainText())
        except Exception as e:
            QMessageBox.critical(self, "Save failed", str(e))
            return
        self.table.item(r, 2).setText(self.hits[r].value.replace("\n", " ⏎ ")[:150])
        self.status.setText("Saved: " + self.hits[r].file)
