"""Small reusable widgets."""
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QPushButton, QWidget


class PathPicker(QWidget):
    """Line edit + Browse button. mode: dir | open | save."""

    def __init__(self, mode="dir", filt="", parent=None):
        super().__init__(parent)
        self.mode, self.filt = mode, filt
        self.edit = QLineEdit()
        btn = QPushButton("Browse…")
        btn.clicked.connect(self.browse)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.edit, 1)
        lay.addWidget(btn)

    def text(self):
        return self.edit.text().strip()

    def setText(self, t):
        self.edit.setText(t)

    def browse(self):
        start = self.text()
        if self.mode == "dir":
            p = QFileDialog.getExistingDirectory(self, "Choose folder", start)
        elif self.mode == "open":
            p, _ = QFileDialog.getOpenFileName(self, "Open", start, self.filt)
        else:
            p, _ = QFileDialog.getSaveFileName(self, "Save", start, self.filt)
        if p:
            self.edit.setText(p)
            self.edit.editingFinished.emit()
