import sys

from PySide6.QtCore import QProcess
from PySide6.QtGui import QFontDatabase, QRawFont
from PySide6.QtWidgets import (QFormLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from ..core import buildplugin
from .widgets import PathPicker


class PluginTab(QWidget):
    """Prepare the BepInEx plugin that supplies the Persian font and RTL for a Unity game."""

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.info = None
        self.game = PathPicker("dir")
        self.report = QLabel("Choose the game folder (where the .exe is).")
        self.report.setWordWrap(True)
        self.detect_btn = QPushButton("Detect")
        self.install_btn = QPushButton("Copy plugin source + build script into the game folder")
        self.run_btn = QPushButton("Run build_plugin.bat (Windows)")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.font = PathPicker("open", "Fonts (*.ttf *.otf)")
        self.font_name = QLineEdit()
        self.font_name.setPlaceholderText("family name, filled in automatically")
        self.glyphs = QLabel()
        self.font_btn = QPushButton("Use this font in the game")
        self.font.edit.editingFinished.connect(self.check_font)
        self.font_btn.clicked.connect(self.apply_font)
        form = QFormLayout()
        form.addRow("Game folder:", self.game)
        form.addRow("Font file (.ttf/.otf):", self.font)
        form.addRow("Font family name:", self.font_name)
        form.addRow("", self.glyphs)
        form.addRow("", self.font_btn)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        for w in (self.detect_btn, self.report, self.install_btn, self.run_btn, self.log):
            lay.addWidget(w)
        lay.addWidget(QLabel(
            "Also needed: BepInEx 5 (x64) unpacked into the game folder, and Vazirmatn-Regular.ttf "
            "inside BepInEx\\plugins and installed in Windows (for all users)."))
        self.detect_btn.clicked.connect(self.detect)
        self.install_btn.clicked.connect(self.install)
        self.run_btn.clicked.connect(self.run)

    def detect(self):
        if not self.game.text():
            return
        self.info = buildplugin.detect(self.game.text())
        i = self.info
        lines = ["Data folder: %s" % (i.data_dir or "not found"),
                 "Backend: %s%s" % (i.backend, "" if i.backend == "mono" else "  (this plugin needs a Mono game)"),
                 "BepInEx: %s" % ("installed" if i.bepinex else "NOT installed")]
        if i.missing:
            lines.append("Missing Unity modules (build may fail): " + ", ".join(i.missing))
        self.report.setText("\n".join(lines))

    def install(self):
        self.detect()
        try:
            bat = buildplugin.install(self.info)
        except (ValueError, OSError, AttributeError) as e:
            QMessageBox.warning(self, "Plugin", str(e))
            return
        self.log.appendPlainText("Written: PersianFont.cs and " + str(bat))

    def run(self):
        if not sys.platform.startswith("win") or self.info is None:
            self.log.appendPlainText("Run build_plugin.bat on Windows, with the game closed.")
            return
        self.proc = QProcess(self)
        self.proc.setWorkingDirectory(str(self.info.folder))
        self.proc.readyReadStandardOutput.connect(
            lambda: self.log.appendPlainText(bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")))
        self.proc.start("cmd", ["/c", "build_plugin.bat"])

    NEEDED = "اآبپتثجچحخدذرزژسشصضطظعغفقکگلمنهوی"

    def check_font(self):
        path = self.font.text()
        if not path:
            return
        fid = QFontDatabase.addApplicationFont(path)
        families = QFontDatabase.applicationFontFamilies(fid) if fid >= 0 else []
        if not families:
            self.glyphs.setText("Could not read this font file.")
            return
        self.font_name.setText(families[0])
        raw = QRawFont(path, 16)
        missing = [c for c in self.NEEDED if not raw.supportsCharacter(ord(c))]
        self.glyphs.setText("All Persian letters are present." if not missing
                            else "Missing letters: " + " ".join(missing))

    def apply_font(self):
        if self.info is None:
            self.detect()
        if self.info is None or not self.font.text():
            QMessageBox.information(self, "Font", "Choose the game folder and a font file first.")
            return
        try:
            f, cfg = buildplugin.set_font(self.info, self.font.text(), self.font_name.text())
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Font", str(e))
            return
        self.log.appendPlainText("Font copied: %s\nConfig written: %s\n"
                                 "No rebuild needed. Restart the game." % (f, cfg))
