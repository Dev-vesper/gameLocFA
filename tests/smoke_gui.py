"""Headless end-to-end check of the GUI: python tests/smoke_gui.py"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QTabWidget

from gameloc.gui.main_window import MainWindow
from gameloc.gui.state import AppState
from gameloc.gui.theme import apply_theme

app = QApplication([])
apply_theme(app)
tmp = Path(tempfile.mkdtemp())
(tmp / "dumps").mkdir()
(tmp / "dumps" / "a-1.json").write_text(json.dumps(
    {"m_text": "Play", "k": [{"m_text": "Hello {0}"}]}), encoding="utf-8")

state = AppState()
state.settings = QSettings(str(tmp / "s.ini"), QSettings.IniFormat)
win = MainWindow(state)
assert not win.windowIcon().isNull()
tabs = win.centralWidget().findChild(QTabWidget)
project, translate, build, search, plugin = (tabs.widget(i) for i in range(5))

project.dump.setText(str(tmp / "dumps")); project.read_fields()   # no store / output chosen
project.scan()
project.task.wait(); app.processEvents()
assert len(state.store.entries) == 2, state.store.entries
assert (tmp / "translations.json").exists()

translate.refresh()
row = translate.model.keys.index("Hello {0}")
translate.table.setCurrentIndex(translate.model.index(row, 0))   # selects through the GUI path
assert translate.current == "Hello {0}"
translate.fa_edit.setPlainText("سلام {0}")                       # typed by the user
assert state.store.entries["Hello {0}"]["fa"] == "سلام {0}"
state.store.set_fa("Play", "شروع")
translate.refresh(); build.refresh()
assert "2 of 2" in build.info.text(), build.info.text()

build.build(); build.task.wait(); app.processEvents()
out = json.loads((tmp / "output_fa" / "a-1.json").read_text(encoding="utf-8"))
assert out["m_text"] != "Play" and "{0}" in out["k"][0]["m_text"], out

search.folder.setText(str(tmp / "dumps")); search.query.setText("hello"); search.run(); search.task.wait(); app.processEvents()
assert len(search.hits) == 1
state.store.set_fa("Play", "")           # leave one text open for the AI batch
translate.copy_batch()
from PySide6.QtGui import QGuiApplication
assert "Play" in QGuiApplication.clipboard().text()
print("GUI smoke test passed")

# alignment tab: save automatic and per-object rules to the selected game's config
alignment_game = tmp / "alignment-game"; (alignment_game / "X_Data").mkdir(parents=True)
plugin.game.setText(str(alignment_game)); plugin.detect()
plugin.keep_alignment.setPlainText("PauseMenu/Back/Label")
plugin.force_right.setPlainText("PauseMenu/Title/Label")
plugin.force_left.setPlainText("PauseMenu/Cancel/Label")
plugin.min_text_length.setValue(42)
plugin.log_texts.setChecked(True)
plugin.apply_alignment()
alignment_cfg = (alignment_game / "BepInEx" / "config" / "ir.test.persianfont.cfg")
alignment_text = alignment_cfg.read_text(encoding="utf-8")
assert "KeepAlignment = PauseMenu/Back/Label" in alignment_text
assert "ForceLeft = PauseMenu/Cancel/Label" in alignment_text
assert "AutoRightAlignMinLength = 42" in alignment_text and "LogTexts = true" in alignment_text
print("alignment tab ok")

# font tab: pick a font from the system, apply to a fake game folder
import glob
fonts = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
if fonts:
    game = tmp / "game"; (game / "X_Data").mkdir(parents=True)
    plugin.game.setText(str(game)); plugin.font.setText(fonts[0]); plugin.check_font()
    assert plugin.font_name.text() and plugin.glyphs.text(), "font check produced nothing"
    plugin.apply_font()
    assert (game / "BepInEx" / "config" / "ir.test.persianfont.cfg").exists()
    print("font tab ok:", plugin.font_name.text(), "|", plugin.glyphs.text())
