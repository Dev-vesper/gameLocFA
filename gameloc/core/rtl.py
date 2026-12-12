"""Persian text preparation for games.

Two ways a game can draw text, so two output modes:

  tmp     TextMeshPro with RTL switched on (our plugin does that).
          Letters are joined, but kept in logical order.
          Latin/digit runs and mirrored punctuation are pre-reversed,
          because TextMeshPro reverses the whole string.
  visual  Anything else (IMGUI, legacy Text, Adventure Creator menus).
          Letters are joined AND put in visual order; long lines are
          wrapped by us, since the game would wrap the reversed text.
  raw     Text is written unchanged.
"""
import re
import textwrap

import arabic_reshaper
from bidi.algorithm import get_display

MODES = ("tmp", "visual", "raw")

MIRROR = str.maketrans("()[]{}«»", ")(][}{»«")
# tags and placeholders that must never be reordered or reversed
PROTECT = re.compile(r"(<[^>]*>|\{[^}]*\}|\[\w+:[^\]]*\])")
LTR_RUN = re.compile(
    r"[A-Za-z0-9\u06F0-\u06F9]+(?:[ .:,\u066C/_-]+[A-Za-z0-9\u06F0-\u06F9]+)*"
)
SHAPED = re.compile("[\uFB50-\uFDFF\uFE70-\uFEFF]")


def for_tmp(text: str) -> str:
    parts = PROTECT.split(arabic_reshaper.reshape(text))
    for i in range(0, len(parts), 2):  # odd items are tags
        parts[i] = LTR_RUN.sub(lambda m: m.group()[::-1], parts[i].translate(MIRROR))
    return "".join(parts)


def for_visual(text: str, width: int = 55, strip: str = "") -> str:
    text = text.replace("\r\n", "\n")
    if strip:
        text = re.sub(strip, "", text)
    out = []
    for paragraph in text.split("\n"):
        for line in textwrap.wrap(paragraph, width) or [""]:
            out.append(get_display(arabic_reshaper.reshape(line), base_dir="R"))
    return "\n".join(out)


def render(text: str, mode: str = "tmp", width: int = 55, strip: str = "") -> str:
    if not text or mode == "raw":
        return text
    if mode == "tmp":
        return for_tmp(text)
    if mode == "visual":
        return for_visual(text, width, strip)
    raise ValueError("unknown mode: " + mode)
