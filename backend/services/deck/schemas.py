"""JSON schemas sent to the model with each request, so the answer has the right shape by construction.

The validators and `normalize_blocks` still check content; these only fix structure (an object with the named
list inside it, notes as one string, known block types)."""
from .blocks import TYPES

STR = {"type": "string"}
INT = {"type": "integer"}


def _obj(required: dict, **optional) -> dict:
    return {"type": "object", "properties": {**required, **optional}, "required": list(required)}


def _list(item: dict) -> dict:
    return {"type": "array", "items": item}


def _enum(*values) -> dict:
    return {"type": "string", "enum": list(values)}


def _block(kind: str, required: dict, **optional) -> dict:
    return _obj({"type": _enum(kind), **required}, **optional)


BLOCKS = [
    _block("stat_row", {"items": _list(_obj({"value": STR, "label": STR}, note=STR))}),
    _block("steps", {"items": _list(_obj({"title": STR, "body": STR}))}),
    _block("diagram", {"nodes": _list(_obj({"id": STR, "label": STR}, detail=STR)),
                       "edges": _list(_obj({"from": STR, "to": STR}, label=STR))}),
    _block("timeline", {"items": _list(_obj({"when": STR, "title": STR}, body=STR))}),
    _block("comparison_table", {"headers": _list(STR), "rows": _list(_list(STR))}),
    _block("matrix_2x2", {"x_label": STR, "y_label": STR, "quadrants": _list(_obj({"title": STR, "body": STR}))}),
    _block("chart", {"kind": _enum("bar", "line", "pie", "donut", "hbar"), "title": STR, "labels": _list(STR),
                     "series": _list(_obj({"name": STR, "values": _list({"type": "number"})}))}, unit=STR, source=STR),
    _block("cards", {"items": _list(_obj({"title": STR, "body": STR}, tag=STR, icon=STR))}),
    _block("before_after", {"before": _obj({"title": STR, "points": _list(STR)}), "after": _obj({"title": STR, "points": _list(STR)})}),
    _block("callout", {"text": STR}, label=STR),
    _block("quote", {"text": STR, "by": STR}),
    _block("headline", {"text": STR}, sub=STR),
    _block("bullets", {"items": _list(STR)}),
]
assert {b["properties"]["type"]["enum"][0] for b in BLOCKS} <= set(TYPES)

FACTS = _obj({
    "facts": _list(_obj({
        "id": STR, "claim": STR, "source": STR,
        "kind": _enum("fact", "process_step", "state", "role", "date", "metric", "definition", "example"),
    }, number={"type": ["string", "null"]})),
}, gaps=_list(STR))

QUERIES = _obj({"queries": _list(STR)}, local=_list(STR))

SPECS = _obj({
    "slides": _list(_obj({
        "n": INT, "kind": _enum("title", "section", "content"), "title": STR, "blocks": _list({"anyOf": BLOCKS}),
        "visual_plan": _enum("diagram", "chart", "cards", "photo", "none"), "notes": STR,
    }, kicker=STR, tagline=STR, image_query=STR)),
})


def storyline(shapes: list[str], archetypes: list[str]) -> dict:
    return _obj({
        "deck_title": STR, "tagline": STR, "archetype": _enum(*archetypes),
        "slides": _list(_obj({
            "n": INT, "role": _enum("title", "section", "content", "closing"), "message": STR, "shape": _enum(*shapes),
            "fact_ids": _list(STR), "visual": _enum("diagram", "chart", "cards", "photo", "none"),
        })),
    })


IMAGE_SCORES = _obj({"images": _list(_obj({"n": INT, "score": INT, "reason": STR}))})

PICTURES = _obj({"images": _list(_obj({"n": INT, "subject": STR, "description": STR, "text": STR}))})

SHEET_CRITIQUE = _obj({
    "slides": _list(_obj({"n": INT, "score": INT, "problems": _list(STR), "fix_instruction": STR})),
})
