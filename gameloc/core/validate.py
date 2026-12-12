"""Checks a translation against its source."""
from collections import Counter

from .rtl import PROTECT, SHAPED


def tokens(text: str):
    return PROTECT.findall(text)


def check(source: str, translation: str):
    """Return a list of human-readable problems (empty = fine)."""
    if not translation:
        return []
    issues = []
    if SHAPED.search(translation):
        issues.append("already shaped text: keep the plain Persian, conversion happens at build")
    a, b = Counter(tokens(source)), Counter(tokens(translation))
    issues += ["missing " + t for t in (a - b).elements()]
    issues += ["extra " + t for t in (b - a).elements()]
    return issues
