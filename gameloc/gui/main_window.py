from pathlib import Path

from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QTabWidget

from .build_tab import BuildTab
from .plugin_tab import PluginTab
from .project_tab import ProjectTab
from .search_tab import SearchTab
from .state import AppState
from .theme import CornerFrame
from .translate_tab import TranslateTab


class MainWindow(QMainWindow):
    def __init__(self, state: AppState = None):
        super().__init__()
        self.state = state or AppState()
        self.setWindowTitle("GameLoc Studio")
        icon = Path(__file__).resolve().parents[2] / "assets" / "GameLocStudio.ico"
        if icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))
        self.resize(1280, 820)
        self.setMinimumSize(980, 650)
        tabs = QTabWidget()
        tabs.addTab(ProjectTab(self.state), "1 · Project")
        tabs.addTab(TranslateTab(self.state), "2 · Translate")
        tabs.addTab(BuildTab(self.state), "3 · Build")
        tabs.addTab(SearchTab(self.state), "Search && edit")
        tabs.addTab(PluginTab(self.state), "Game plugin")
        self.setCentralWidget(CornerFrame(tabs))
        self.statusBar().showMessage("Ready")

        menu = self.menuBar().addMenu("&Project")
        for text, fn in (("New…", self.new_project), ("Open…", self.open_project),
                         ("Save", self.save_project)):
            act = QAction(text, self)
            act.triggered.connect(fn)
            menu.addAction(act)

        last = self.state.settings.value("last_project", "")
        if last and Path(last).exists():
            try:
                self.state.open_project(last)
            except (ValueError, OSError):
                pass

    def new_project(self):
        p, _ = QFileDialog.getSaveFileName(self, "New project", "project.gloc.json", "GameLoc (*.gloc.json)")
        if p:
            self.state.project = type(self.state.project)()
            self.state.project_file = p
            self.state.save_project()
            self.state.load_store()
            self.state.project_changed.emit()

    def open_project(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open project", "", "GameLoc (*.gloc.json *.json)")
        if p:
            try:
                self.state.open_project(p)
            except (ValueError, OSError, TypeError) as e:
                QMessageBox.warning(self, "Open", str(e))

    def save_project(self):
        try:
            self.state.save_project()
            self.state.save_store()
        except ValueError:
            self.new_project()

    def closeEvent(self, event):
        try:
            self.state.save_store()
        except ValueError:
            pass
        super().closeEvent(event)
