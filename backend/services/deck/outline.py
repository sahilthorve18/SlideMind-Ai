"""The storyline as something a person can edit before any slide is written."""
import copy
import re

MIN_SLIDES, MAX_SLIDES, MAX_CHARS = 3, 20, 160


def public(story: dict) -> dict:
    return {"deck_title": story["deck_title"],
            "slides": [{"key": i, "message": str(s.get("message") or "")} for i, s in enumerate(story["slides"], 1)]}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 3}


def _matching_facts(message: str, facts: list[dict], limit=6) -> list[str]:
    want = _words(message)
    scored = sorted(((len(want & _words(f["claim"])), -i, f["id"]) for i, f in enumerate(facts)), reverse=True)
    return [fid for hits, _, fid in scored if hits][:limit]


def apply(story: dict, facts: list[dict], edits: dict) -> tuple[dict, str]:
    """Returns (new story, the words the user typed). Raises ValueError with a message the user can act on.
    Slides are matched by 'key'; a slide without one is new. Order, wording, additions and removals all count."""
    rows = edits.get("slides")
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError("The outline must be a list of slides.")
    rows = [(r.get("key"), " ".join(str(r.get("message") or "").split())[:MAX_CHARS]) for r in rows]
    rows = [r for r in rows if r[1]]
    if not MIN_SLIDES <= len(rows) <= MAX_SLIDES:
        raise ValueError(f"An outline needs {MIN_SLIDES} to {MAX_SLIDES} slides with text.")
    old = {i: s for i, s in enumerate(story["slides"], 1)}
    slides, typed, seen = [], [], set()
    for key, message in rows:
        src = old.get(key) if isinstance(key, int) and not isinstance(key, bool) and key not in seen else None
        if src:
            seen.add(key)
            s = copy.deepcopy(src)
            if message != " ".join(str(src.get("message") or "").split()):
                typed.append(message)
                s.update(message=message, shape="any", fact_ids=list(dict.fromkeys([*_matching_facts(message, facts), *(src.get("fact_ids") or [])]))[:8])
        else:
            typed.append(message)
            s = {"role": "content", "message": message, "shape": "any", "visual": "none",
                 "fact_ids": _matching_facts(message, facts) or [f["id"] for f in facts[:6]]}
        slides.append(s)
    for i, s in enumerate(slides):
        s["n"] = i + 1
        if i == 0:
            s["role"] = "title"
        elif i == len(slides) - 1:
            s["role"] = "closing"
        elif s.get("role") in ("title", "closing"):
            s["role"] = "content"
    title = " ".join(str(edits.get("deck_title") or "").split())[:120] or story["deck_title"]
    if title != story["deck_title"]:
        typed.append(title)
    return {**story, "deck_title": title, "slides": slides}, " ".join(typed)
