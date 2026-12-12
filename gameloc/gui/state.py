"""Shared application state: project settings, profile, translation store."""
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, Signal

from ..core.profiles import Profile, load_profiles
from ..core.store import Store


@dataclass
class Project:
    dump_dir: str = ""
    out_dir: str = ""
    store_path: str = ""
    profile_name: str = "TextMeshPro m_text"


class AppState(QObject):
    project_changed = Signal()   # paths / profile changed
    store_changed = Signal()     # entries added or reloaded

    def __init__(self):
        super().__init__()
        self.project = Project()
        self.project_file = ""
        self.profiles = load_profiles()
        self.store = Store()
        self.settings = QSettings("GameLoc", "Studio")

    @property
    def profile(self) -> Profile:
        return self.profiles.get(self.project.profile_name) or next(iter(self.profiles.values()))

    def reload_profiles(self):
        self.profiles = load_profiles()

    # ---- project file ----
    def open_project(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.project = Project(**{k: v for k, v in data.items() if k in Project.__annotations__})
        self.project_file = str(path)
        self.settings.setValue("last_project", self.project_file)
        self.load_store()
        self.project_changed.emit()

    def save_project(self, path=None):
        if path:
            self.project_file = str(path)
        if not self.project_file:
            raise ValueError("no project file")
        Path(self.project_file).write_text(
            json.dumps(asdict(self.project), ensure_ascii=False, indent=2), encoding="utf-8")
        self.settings.setValue("last_project", self.project_file)

    def load_store(self):
        self.store = Store()
        p = self.project.store_path
        if p and Path(p).exists():
            self.store.load(p)
        elif p:
            self.store.path = Path(p)
        self.store_changed.emit()

    def save_store(self):
        if self.store.path:
            self.store.save()
