"""Search any string value in a folder of JSON dumps and edit it in place."""
import shutil
from dataclasses import dataclass

from .dumps import iter_json, load_json, save_json


@dataclass
class Hit:
    file: str
    keys: tuple
    value: str


def _walk(node, keys=()):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk(v, keys + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, keys + (i,))
    elif isinstance(node, str):
        yield keys, node


def search(folder, query, exact=False, case=False, limit=5000, progress=None):
    hits, bad = [], 0
    files = list(iter_json(folder))
    q = query if case else query.lower()
    for i, path in enumerate(files):
        if progress:
            progress(i, len(files))
        try:
            data = load_json(path)
        except (ValueError, OSError):
            bad += 1
            continue
        for keys, value in _walk(data):
            v = value if case else value.lower()
            if (v == q) if exact else (q in v):
                hits.append(Hit(str(path), keys, value))
                if len(hits) >= limit:
                    return hits, bad
    return hits, bad


def replace_value(hit: Hit, new: str, backup=True):
    """Change one value. A .bak copy is made once, before the first edit."""
    data = load_json(hit.file)
    node = data
    for k in hit.keys[:-1]:
        node = node[k]
    node[hit.keys[-1]] = new
    if backup:
        bak = hit.file + ".bak"
        try:
            with open(bak, "xb") as dst, open(hit.file, "rb") as src:
                shutil.copyfileobj(src, dst)
        except FileExistsError:
            pass
    save_json(hit.file, data)
    hit.value = new
