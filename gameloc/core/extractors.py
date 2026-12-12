"""Find texts in dumps (scan) and write translations back (apply)."""
from dataclasses import dataclass, field
from pathlib import Path

from .dumps import iter_json, load_json, save_json
from .profiles import Profile
from .rtl import render


@dataclass
class Entry:
    key: str
    source: str
    id: str = ""
    type: str = ""
    ctx: str = ""
    count: int = 0


@dataclass
class Report:
    files_written: int = 0
    entries_written: int = 0
    unreadable: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def _dig(node, path):
    for p in path:
        try:
            node = node[p]
        except (KeyError, IndexError, TypeError):
            return None
    return node


def _walk_field(node, name):
    """Yield each dict and matching string field name, regardless of casing."""
    if isinstance(node, dict):
        folded_name = name.casefold()
        for key, value in node.items():
            if isinstance(key, str) and key.casefold() == folded_name and isinstance(value, str):
                yield node, key
        for v in node.values():
            yield from _walk_field(v, name)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_field(v, name)


def _records(profile: Profile, data):
    """Yield (key, record, id, type, source field name) for each record."""
    if profile.kind == "field":
        for rec, field_name in _walk_field(data, profile.field):
            if rec[field_name].strip():
                yield rec[field_name], rec, "", field_name, field_name
        return
    items = _dig(data, profile.array_path)
    if not isinstance(items, list):
        return
    for rec in items:
        if not isinstance(rec, dict) or profile.id_key not in rec:
            continue
        rtype = rec.get(profile.type_key, "") if profile.type_key else ""
        if rtype in profile.skip_types:
            continue
        rid = str(rec[profile.id_key])
        yield rid, rec, rid, rtype, None


def scan(profile: Profile, folder, progress=None) -> dict:
    entries = {}
    files = list(iter_json(folder))
    for i, path in enumerate(files):
        if progress:
            progress(i, len(files))
        try:
            data = load_json(path)
        except (ValueError, OSError):
            continue
        for key, rec, rid, rtype, _ in _records(profile, data):
            e = entries.get(key)
            if e is None:
                source = key if profile.kind == "field" else str(rec.get(profile.source_key, ""))
                ctx = str(rec.get(profile.context_key, "")) if profile.context_key else ""
                e = entries[key] = Entry(key, source, rid, str(rtype), ctx)
            e.count += 1
    if progress:
        progress(len(files), len(files))
    return entries


def _set_target(profile: Profile, rec, value):
    holder = rec
    for p in profile.target_path[:-1]:
        holder = holder.setdefault(p, {})
    slot = holder.setdefault(profile.target_path[-1], [])
    if not isinstance(slot, list):
        return False
    while len(slot) <= profile.target_index:
        slot.append("")
    slot[profile.target_index] = value
    return True


def apply(profile: Profile, folder, out_dir, translations: dict, types=None, progress=None) -> Report:
    """Write changed dumps into out_dir (same file names). Originals stay untouched.

    translations: key -> plain Persian text. types: key -> entry type (optional).
    """
    report = Report()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = list(iter_json(folder))
    for i, path in enumerate(files):
        if progress:
            progress(i, len(files))
        try:
            data = load_json(path)
        except (ValueError, OSError):
            report.unreadable.append(path.name)
            continue
        n = 0
        for key, rec, rid, rtype, field_name in _records(profile, data):
            fa = translations.get(key, "")
            if not fa:
                continue
            mode = profile.mode_for(rid or None, rtype if rtype != "" else None)  # type 0 is valid
            value = render(fa, mode, profile.width, profile.strip_pattern)
            if profile.kind == "field":
                if field_name is None:
                    raise RuntimeError("matched field name is missing")
                rec[field_name] = value
            elif not _set_target(profile, rec, value):
                report.warnings.append("%s: target of %s is not a list" % (path.name, key))
                continue
            n += 1
        if n:
            save_json(out / path.name, data)
            report.files_written += 1
            report.entries_written += n
    if progress:
        progress(len(files), len(files))
    return report
