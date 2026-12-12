import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import (QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from ..core import extractors
from ..core.validate import check
from .tasks import Task


class BuildTab(QWidget):
    """Writes the translated dumps to the output folder (originals are not touched)."""

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.info = QLabel()
        self.btn = QPushButton("Build translated dumps")
        self.btn.setProperty("variant", "primary")
        self.open_btn = QPushButton("Open output folder")
        self.bar = QProgressBar()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay = QVBoxLayout(self)
        for w in (self.info, self.btn, self.bar, self.log, self.open_btn):
            lay.addWidget(w)
        lay.setStretch(3, 1)
        self.btn.clicked.connect(self.build)
        self.open_btn.clicked.connect(self.open_out)
        state.store_changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        entries = self.state.store.entries
        done = len(self.state.store.translations())
        warn = sum(1 for e in entries.values() if check(e["src"], e.get("fa", "")))
        self.info.setText("%d of %d texts translated · %d with warnings" % (done, len(entries), warn))

    def build(self):
        pr, st = self.state.project, self.state.store
        if not pr.dump_dir or not pr.out_dir:
            QMessageBox.information(self, "Build", "Set dump and output folders on the Project tab.")
            return
        tr = st.translations()
        if not tr:
            QMessageBox.information(self, "Build", "Nothing is translated yet.")
            return
        profile = self.state.profile
        self.btn.setEnabled(False)
        self.log.clear()
        self.task = Task(lambda cb: extractors.apply(profile, pr.dump_dir, pr.out_dir, tr, progress=cb), self)
        self.task.progress.connect(lambda i, n: (self.bar.setMaximum(max(n, 1)), self.bar.setValue(i)))
        self.task.done.connect(self.finished)
        self.task.failed.connect(self.failed)
        self.task.start()

    def finished(self, rep):
        self.btn.setEnabled(True)
        self.log.appendPlainText("%d texts written into %d files." % (rep.entries_written, rep.files_written))
        for name in rep.unreadable:
            self.log.appendPlainText("unreadable: " + name)
        for w in rep.warnings:
            self.log.appendPlainText("warning: " + w)
        self.log.appendPlainText("Next: UABEA → Import Dump for each file, then save the asset.")

    def failed(self, msg):
        self.btn.setEnabled(True)
        self.log.appendPlainText(msg)

    def open_out(self):
        p = self.state.project.out_dir
        if not p or not Path(p).is_dir():
            return
        if sys.platform.startswith("win"):
            os.startfile(p)  # noqa
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", p])
