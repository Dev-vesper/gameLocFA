import json
from pathlib import Path

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from ..core import extractors
from ..core.profiles import Profile, save_user_profile
from .tasks import Task
from .widgets import PathPicker


class ProfileDialog(QDialog):
    """Edit a profile as JSON; saving creates/overrides a user profile."""

    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Profile (JSON)")
        self.resize(560, 520)
        self.edit = QPlainTextEdit(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2))
        self.result_profile = None
        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept_)
        box.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Change the name to keep the original. Modes: tmp, visual, raw."))
        lay.addWidget(self.edit)
        lay.addWidget(box)

    def accept_(self):
        try:
            self.result_profile = Profile.from_dict(json.loads(self.edit.toPlainText()))
        except (ValueError, TypeError) as e:
            QMessageBox.warning(self, "Invalid profile", str(e))
            return
        self.accept()


class ProjectTab(QWidget):
    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state = state
        self.dump = PathPicker("dir")
        self.out = PathPicker("dir")
        self.store = PathPicker("save", "Translations (*.json)")
        self.profile = QComboBox()
        edit = QPushButton("View / edit profile…")
        edit.clicked.connect(self.edit_profile)
        self.desc = QLabel()
        self.desc.setWordWrap(True)
        self.scan_btn = QPushButton("Scan dumps for texts")
        self.scan_btn.setProperty("variant", "primary")
        self.scan_btn.clicked.connect(self.scan)
        self.bar = QProgressBar()
        self.summary = QLabel("")

        form = QFormLayout()
        form.addRow("Dump folder (JSON; recursive m_Text scan):", self.dump)
        form.addRow("Output folder:", self.out)
        form.addRow("Translations file (created automatically if empty):", self.store)
        form.addRow("Profile:", self.profile)
        form.addRow("", edit)
        form.addRow("", self.desc)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.scan_btn)
        lay.addWidget(self.bar)
        lay.addWidget(self.summary)
        lay.addStretch(1)

        for w in (self.dump, self.out, self.store):
            w.edit.editingFinished.connect(self.read_fields)
        self.profile.currentTextChanged.connect(self.read_fields)
        state.project_changed.connect(self.refresh)
        self.refresh()

    def refresh(self):
        p = self.state.project
        self.profile.blockSignals(True)
        self.profile.clear()
        self.profile.addItems(list(self.state.profiles))
        self.profile.setCurrentText(p.profile_name)
        self.profile.blockSignals(False)
        self.dump.setText(p.dump_dir)
        self.out.setText(p.out_dir)
        self.store.setText(p.store_path)
        self.desc.setText(self.state.profile.description)

    def read_fields(self, *_):
        p = self.state.project
        old_store = p.store_path
        p.dump_dir, p.out_dir, p.store_path = self.dump.text(), self.out.text(), self.store.text()
        if self.profile.currentText():
            p.profile_name = self.profile.currentText()
        self.desc.setText(self.state.profile.description)
        if p.store_path != old_store:
            self.state.load_store()

    def edit_profile(self):
        dlg = ProfileDialog(self.state.profile, self)
        if dlg.exec() and dlg.result_profile:
            save_user_profile(dlg.result_profile)
            self.state.reload_profiles()
            self.state.project.profile_name = dlg.result_profile.name
            self.refresh()

    def scan(self):
        self.read_fields()
        pr = self.state.project
        if not pr.dump_dir:
            QMessageBox.information(self, "Scan", "Choose the dump folder first.")
            return
        base = Path(pr.dump_dir).parent
        if not pr.store_path:   # created by the tool, you do not need to prepare it
            self.store.setText(str(base / "translations.json"))
        if not pr.out_dir:
            self.out.setText(str(base / "output_fa"))
        self.read_fields()
        pr = self.state.project
        profile = self.state.profile
        self.scan_btn.setEnabled(False)
        self.task = Task(lambda cb: extractors.scan(profile, pr.dump_dir, cb), self)
        self.task.progress.connect(lambda i, n: (self.bar.setMaximum(max(n, 1)), self.bar.setValue(i)))
        self.task.done.connect(self.scanned)
        self.task.failed.connect(self.failed)
        self.task.start()

    def scanned(self, entries):
        added, orphans = self.state.store.sync(entries)
        self.state.save_store()
        self.state.store_changed.emit()
        self.scan_btn.setEnabled(True)
        self.summary.setText("%d texts found, %d new, %d no longer in dumps."
                             % (len(entries), added, orphans))

    def failed(self, msg):
        self.scan_btn.setEnabled(True)
        QMessageBox.critical(self, "Scan failed", msg)
