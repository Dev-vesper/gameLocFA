"""The translation table of one project (a single JSON file).

{
  "meta":    {"glossary": "term = ترجمه", ...},
  "entries": {"<key>": {"src": "...", "fa": "...", "id": "", "type": "", "ctx": ""}}
}
Translations are kept as plain Persian. Shaping/reversing is done at build time.
"""
import csv
import json
from pathlib import Path


class Store:
    def __init__(self):
        self.path = None
        self.meta = {}
        self.entries = {}

    # ---- file ----
    def load(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        self.path = Path(path)
        self.meta = data.get("meta", {})
        self.entries = data.get("entries", {})

    def save(self, path=None):
        if path:
            self.path = Path(path)
        if not self.path:
            raise ValueError("no path set")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"meta": self.meta, "entries": self.entries}
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- content ----
    def sync(self, scanned: dict):
        """Merge a scan result. Existing translations are kept."""
        added = 0
        for key, e in scanned.items():
            cur = self.entries.get(key)
            if cur is None:
                self.entries[key] = {"src": e.source, "fa": "", "id": e.id, "type": e.type, "ctx": e.ctx}
                added += 1
            else:
                cur.update(src=e.source, id=e.id, type=e.type, ctx=e.ctx)
        orphans = len([k for k in self.entries if k not in scanned])
        if self.entries and all(k.isdigit() for k in self.entries):
            self.entries = dict(sorted(self.entries.items(), key=lambda kv: int(kv[0])))
        return added, orphans

    def set_fa(self, key, text):
        self.entries[key]["fa"] = text

    def translations(self):
        return {k: e["fa"] for k, e in self.entries.items() if e.get("fa")}

    def types(self):
        return {k: e.get("type", "") for k, e in self.entries.items()}

    def untranslated(self):
        return [k for k, e in self.entries.items() if not e.get("fa")]

    # ---- batches for an AI translator ----
    def batch(self, size, only_untranslated=True):
        keys = self.untranslated() if only_untranslated else list(self.entries)
        items = []
        for k in keys[:size]:
            e = self.entries[k]
            item = {"key": k, "src": e["src"]}
            if e.get("ctx"):
                item["speaker"] = e["ctx"]
            items.append(item)
        return items

    def import_pairs(self, pairs: dict):
        """pairs: key -> Persian text. Returns (updated, unknown_keys)."""
        updated, unknown = 0, []
        for k, fa in pairs.items():
            if k in self.entries:
                self.entries[k]["fa"] = fa
                updated += 1
            else:
                unknown.append(k)
        return updated, unknown

    # ---- csv (Excel friendly) ----
    def export_csv(self, path):
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["key", "source", "translation"])
            for k, e in self.entries.items():
                w.writerow([k, e["src"], e.get("fa", "")])

    def import_csv(self, path):
        pairs = {}
        with open(path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("key") is not None and row.get("translation"):
                    pairs[row["key"]] = row["translation"]
        return self.import_pairs(pairs)
