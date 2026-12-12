"""Reading and writing UABEA JSON dumps."""
import json
from pathlib import Path


def load_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def iter_json(folder):
    """Yield every *.json file under folder, sorted."""
    yield from sorted(Path(folder).rglob("*.json"))
