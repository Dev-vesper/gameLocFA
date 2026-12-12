"""A profile tells the tool where the text lives in a dump and how to draw it.

Two kinds:
  field  every string stored under one field name (for example m_text of
         TextMeshPro components). The text itself is the key.
  table  a list of records with an id (dialogue tables). The id is the key.
"""
import json
from dataclasses import asdict, dataclass, fields
from dataclasses import field as dc_field
from pathlib import Path

from .rtl import MODES

BUILTIN_DIR = Path(__file__).resolve().parent.parent / "profiles"
USER_DIR = Path.home() / ".gameloc" / "profiles"


@dataclass
class Profile:
    name: str
    kind: str = "field"                      # "field" | "table"
    description: str = ""
    # kind = field
    field: str = "m_text"
    # kind = table
    array_path: list = dc_field(default_factory=lambda: ["lines", "Array"])
    id_key: str = "lineID"
    source_key: str = "text"
    target_path: list = dc_field(default_factory=lambda: ["translationText", "Array"])
    target_index: int = 0
    type_key: str = ""
    context_key: str = ""
    skip_types: list = dc_field(default_factory=list)
    # drawing
    default_mode: str = "tmp"
    mode_by_type: dict = dc_field(default_factory=dict)   # {"0": "visual"}; field profiles may use field names
    mode_by_id: list = dc_field(default_factory=list)     # [{"from": 1, "to": 9, "mode": "visual"}]
    width: int = 55
    strip_pattern: str = ""                            # removed in visual mode

    def mode_for(self, entry_id=None, entry_type=None) -> str:
        if entry_id is not None:
            try:
                n = int(entry_id)
                for rule in self.mode_by_id:
                    if rule["from"] <= n <= rule["to"]:
                        return rule["mode"]
            except (ValueError, KeyError, TypeError):
                pass
        if entry_type is not None and str(entry_type) in self.mode_by_type:
            return self.mode_by_type[str(entry_type)]
        return self.default_mode

    def validate(self):
        if self.kind not in ("field", "table"):
            raise ValueError("kind must be 'field' or 'table'")
        modes = [self.default_mode, *self.mode_by_type.values(),
                 *(r.get("mode") for r in self.mode_by_id)]
        for m in modes:
            if m not in MODES:
                raise ValueError("unknown mode: %s" % m)
        return self

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known}).validate()


def load_profiles():
    """Built-in profiles first, user profiles override by name."""
    result = {}
    for folder in (BUILTIN_DIR, USER_DIR):
        if folder.is_dir():
            for path in sorted(folder.glob("*.json")):
                try:
                    p = Profile.from_dict(json.loads(path.read_text(encoding="utf-8")))
                    result[p.name] = p
                except (ValueError, TypeError, KeyError):
                    continue
    return result


def save_user_profile(profile: Profile):
    USER_DIR.mkdir(parents=True, exist_ok=True)
    path = USER_DIR / (profile.name.replace("/", "_") + ".json")
    path.write_text(json.dumps(profile.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    return path
