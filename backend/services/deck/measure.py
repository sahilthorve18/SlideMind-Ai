"""Design defects that can be measured on a slide's scene, without asking a model. Each defect costs points out of 100."""
from . import fit as F
from .validators import _text_bbox

MIN_BODY_PT = 12


def _lum(h: str) -> float:
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _backdrop(scene: dict, upto: int, x: float, y: float) -> str | None:
    """Colour behind a point, from the shapes drawn before item `upto`; None over a photo."""
    col: str | None = scene["bg"]
    for p in scene["items"][:upto]:
        if p["k"] in ("rect", "ellipse", "image") and p["x"] <= x <= p["x"] + p["w"] and p["y"] <= y <= p["y"] + p["h"]:
            if p["k"] == "image":
                col = None
            elif p.get("fill"):
                a = p.get("alpha", 1)
                if a >= 1:
                    col = p["fill"]
                elif col:
                    col = "".join(f"{round(int(col[i:i + 2], 16) * (1 - a) + int(p['fill'][i:i + 2], 16) * a):02X}" for i in (0, 2, 4))
    return col


def defects(scene: dict) -> list[dict]:
    """[{problem, cost, fix}]"""
    out = []
    texts = [(i, p) for i, p in enumerate(scene["items"]) if p["k"] == "text" and str(p.get("text") or "").strip()]
    boxes = [(_text_bbox(p), p) for _, p in texts]
    for i, (a, pa) in enumerate(boxes):
        hit = next((pb for b, pb in boxes[i + 1:] if min(a[2], b[2]) - max(a[0], b[0]) > 0.03 and min(a[3], b[3]) - max(a[1], b[1]) > 0.03), None)
        if hit:
            out.append({"problem": f"text overlaps: '{pa['text'][:30]}' and '{hit['text'][:30]}'", "cost": 30, "fix": "Use less text or fewer items."})
            break
    if any(b[3] > 7.5 + 0.02 or b[2] > 13.333 + 0.05 for b, _ in boxes):
        out.append({"problem": "text runs off the slide", "cost": 30, "fix": "Shorten the text."})
    body = [(p, i) for i, p in texts if p.get("g", 0) >= 1]
    small = min((p["size"] for p, _ in body), default=99)
    if small < MIN_BODY_PT:
        out.append({"problem": f"text as small as {small:g} pt", "cost": 20, "fix": "Cut the wording by a third or use fewer items."})
    if scene.get("warnings"):
        out.append({"problem": "text was cut off to fit", "cost": 25, "fix": "Shorten the text."})
    for i, p in texts:
        back = _backdrop(scene, i, p["x"] + p["w"] / 2, p["y"] + min(p["h"], F.height_in(1, p["size"])) / 2)
        if back and contrast(p["color"], back) < (3.0 if p["size"] >= 18 else 3.6) and p.get("g", 0) >= 1:
            out.append({"problem": f"low contrast on '{p['text'][:30]}'", "cost": 15, "fix": "Use a different block type."})
            break
    # how far down the content reaches (a panel counts only as deep as something is drawn in it)
    content = [p for p in scene["items"] if p.get("g", 0) >= 1]
    if scene.get("kind") == "content" and content:
        low = max((p["y"] + p["h"]) if p["k"] != "line" else max(p["y1"], p["y2"]) for p in content)
        if low < 4.7:
            out.append({"problem": "the lower third of the slide is empty", "cost": 15,
                        "fix": "Add a second block from the same facts (a callout, a stat or a chart), or use a block that fills the space."})
    return out


def score(scene: dict) -> int:
    return max(0, 100 - sum(d["cost"] for d in defects(scene)))
