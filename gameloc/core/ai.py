"""Prompt for an AI translator and parser for its answer."""
import json
import re

PROMPT = """You are translating video game text into natural, fluent Persian (Farsi).

Rules:
- Return ONLY a JSON array. Each item: {{"key": <same key>, "fa": <Persian translation>}}.
- Keep every tag and placeholder exactly as in the source: <...>, {{...}}, [wait:1], and line breaks (\\n).
- Do not translate or change the keys.
- Use standard Persian letters and the half-space (ZWNJ) where normal. Use Persian digits.
- Keep the tone of the speaker. Short UI labels should stay short.
{glossary}{note}
Texts:
{items}
"""


def build_prompt(items, glossary="", note=""):
    g = "\nGlossary (use these translations):\n" + glossary.strip() + "\n" if glossary.strip() else ""
    n = "\nExtra notes: " + note.strip() + "\n" if note.strip() else ""
    return PROMPT.format(glossary=g, note=n, items=json.dumps(items, ensure_ascii=False, indent=2))


def parse_result(text: str) -> dict:
    """Accept a JSON array of {key, fa} or an object {key: fa}; ignore code fences."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M).strip()
    try:
        data = json.loads(text)
    except ValueError:
        m = re.search(r"(\[.*\]|\{.*\})", text, re.S)
        if not m:
            raise ValueError("no JSON found in the answer")
        data = json.loads(m.group(1))
    if isinstance(data, dict):
        return {str(k): str(v) for k, v in data.items()}
    pairs = {}
    for item in data:
        fa = item.get("fa", item.get("translation"))
        if "key" in item and isinstance(fa, str):
            pairs[str(item["key"])] = fa
    return pairs
