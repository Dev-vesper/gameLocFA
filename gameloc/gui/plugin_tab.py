import sys
from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtGui import QFontDatabase, QRawFont
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QGroupBox, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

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
        self.install_btn = QPushButton("Install BepInEx, default font, and plugin build files")
        self.run_btn = QPushButton("Run build_plugin.bat (Windows)")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.font = PathPicker("open", "Fonts (*.ttf *.otf)")
        self.font.setText(str(buildplugin.DEFAULT_FONT_PATH))
        self.font_name = QLineEdit()
        self.font_name.setPlaceholderText("family name, filled in automatically")
        self.glyphs = QLabel()
        self.font_btn = QPushButton("Use this font in the game")
        self.font_btn.setProperty("variant", "primary")
        self.keep_alignment = QPlainTextEdit()
        self.force_right = QPlainTextEdit()
        self.force_left = QPlainTextEdit()
        for edit in (self.keep_alignment, self.force_right, self.force_left):
            edit.setMaximumHeight(70)
            edit.setPlaceholderText("One full object path per line, e.g. PauseMenu/Back/Label")
        self.min_text_length = QSpinBox()
        self.min_text_length.setRange(0, 100000)
        self.min_text_length.setValue(30)
        self.log_texts = QCheckBox("Log full paths of Persian text objects")
        self.alignment_btn = QPushButton("Save alignment settings")
        self.alignment_btn.setProperty("variant", "primary")
        self.font.edit.editingFinished.connect(self.check_font)
        self.font_btn.clicked.connect(self.apply_font)
        self.check_font()
        form = QFormLayout()
        form.addRow("Game folder:", self.game)
        form.addRow("Font file (.ttf/.otf):", self.font)
        form.addRow("Font family name:", self.font_name)
        form.addRow("", self.glyphs)
        form.addRow("", self.font_btn)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        alignment_box = QGroupBox("Text alignment")
        alignment_form = QFormLayout(alignment_box)
        alignment_form.addRow("Keep existing alignment:", self.keep_alignment)
        alignment_form.addRow("Force right:", self.force_right)
        alignment_form.addRow("Force left:", self.force_left)
        alignment_form.addRow("Auto-right-align above (characters):", self.min_text_length)
        alignment_form.addRow("", self.log_texts)
        alignment_form.addRow("", self.alignment_btn)
        lay.addWidget(alignment_box)
        for w in (self.detect_btn, self.report, self.install_btn, self.run_btn, self.log):
            lay.addWidget(w)
        lay.addWidget(QLabel(
            "The installer includes BepInEx 5 (Windows x64) and Vazirmatn-Regular.ttf. "
            "Install Vazirmatn in Windows for all users; choose another .ttf/.otf above to use a custom font."))
        self.detect_btn.clicked.connect(self.detect)
        self.install_btn.clicked.connect(self.install)
        self.run_btn.clicked.connect(self.run)
        self.alignment_btn.clicked.connect(self.apply_alignment)

    def detect(self):
        if not self.game.text():
            return
        self.info = buildplugin.detect(self.game.text())
        i = self.info
        try:
            settings = buildplugin.get_alignment_settings(i)
            self.keep_alignment.setPlainText(settings["KeepAlignment"])
            self.force_right.setPlainText(settings["ForceRight"])
            self.force_left.setPlainText(settings["ForceLeft"])
            self.min_text_length.setValue(settings["AutoRightAlignMinLength"])
            self.log_texts.setChecked(settings["LogTexts"])
            font_settings = buildplugin.get_font_settings(i)
            configured_font = Path(font_settings["File"])
            if not configured_font.is_absolute():
                configured_font = i.folder / "BepInEx" / "plugins" / configured_font
            if configured_font.is_file():
                self.font.setText(str(configured_font))
            else:
                self.font.setText(str(buildplugin.DEFAULT_FONT_PATH))
            self.check_font()
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "Plugin config", str(e))
        lines = ["Data folder: %s" % (i.data_dir or "not found"),
                 "Backend: %s%s" % (i.backend, "" if i.backend == "mono" else "  (this plugin needs a Mono game)"),
                 "BepInEx: %s" % ("installed" if i.bepinex else "NOT installed")]
        if i.missing:
            lines.append("Missing Unity modules (build may fail): " + ", ".join(i.missing))
        self.report.setText("\n".join(lines))

    def install(self):
        if not self._ensure_detected():
            return
        try:
            bat = buildplugin.install(self.info)
        except (ValueError, OSError, AttributeError) as e:
            QMessageBox.warning(self, "Plugin", str(e))
            return
        self.detect()
        self.log.appendPlainText(
            "BepInEx is ready; any existing installation was left untouched.\n"
            "Default Vazirmatn installed; any existing font selection was preserved.\n"
            "Written: PersianFont.cs and " + str(bat))

    def apply_alignment(self):
        if not self._ensure_detected():
            return
        try:
            cfg = buildplugin.set_alignment(
                self.info,
                self.keep_alignment.toPlainText(),
                self.force_right.toPlainText(),
                self.force_left.toPlainText(),
                self.min_text_length.value(),
                self.log_texts.isChecked())
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Alignment", str(e))
            return
        self.log.appendPlainText("Alignment config written: %s\nRestart the game to apply changes." % cfg)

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
        if not self._ensure_detected() or not self.font.text():
            QMessageBox.information(self, "Font", "Choose the game folder and a font file first.")
            return
        try:
            f, cfg = buildplugin.set_font(self.info, self.font.text(), self.font_name.text())
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Font", str(e))
            return
        self.log.appendPlainText("Font copied: %s\nConfig written: %s\n"
                                 "No rebuild needed. Restart the game." % (f, cfg))

    def _ensure_detected(self):
        if not self.game.text():
            self.info = None
            return False
        if self.info is None or self.info.folder.resolve() != Path(self.game.text()).resolve():
            self.detect()
        return self.info is not None
