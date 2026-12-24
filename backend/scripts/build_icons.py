"""Rebuild assets/icons.json from Lucide (ISC licence): python scripts/build_icons.py  (needs fonttools, requests)
Every icon becomes one path of absolute M/L/C/Z commands on a 24x24 grid, which PowerPoint, PDF and browsers can all draw."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path

NAMES = """arrow-down arrow-right x activity alarm-clock anchor apple atom award banknote battery-charging bike book-open brain briefcase bug building-2 bus calendar
camera car chart-line check circle-alert circle-dollar-sign clipboard-list clock cloud cloud-rain code coins compass cpu database dna droplets
ear earth eye factory file-text fish flag flame flask-conical globe graduation-cap hammer handshake heart heart-pulse house key landmark
languages laptop layers leaf lightbulb link lock mail map-pin megaphone message-circle mic microscope milk moon mountain music network
package palette pen-tool phone piggy-bank pill plane plug puzzle recycle rocket route ruler scale scissors search send server settings
shield shield-check shopping-cart smartphone snowflake sparkles sprout star stethoscope store sun target telescope tent thermometer ticket
timer train-front trash-2 tree-pine trees trending-down trending-up triangle-alert trophy truck umbrella user users utensils volcano wallet
warehouse waves wheat wifi wind wrench zap""".split()


def arc_box(x, y, w, h, r):
    return f"M{x + r} {y}H{x + w - r}A{r} {r} 0 0 1 {x + w} {y + r}V{y + h - r}A{r} {r} 0 0 1 {x + w - r} {y + h}H{x + r}A{r} {r} 0 0 1 {x} {y + h - r}V{y + r}A{r} {r} 0 0 1 {x + r} {y}Z" \
        if r else f"M{x} {y}H{x + w}V{y + h}H{x}Z"


def to_d(el) -> str:
    tag, a = el.tag.split("}")[-1], el.attrib
    n = lambda k, d=0: float(a.get(k, d))  # noqa: E731
    if tag == "path":
        return a["d"]
    if tag == "circle" or tag == "ellipse":
        rx, ry = (n("r"), n("r")) if tag == "circle" else (n("rx"), n("ry"))
        return f"M{n('cx') - rx} {n('cy')}A{rx} {ry} 0 1 0 {n('cx') + rx} {n('cy')}A{rx} {ry} 0 1 0 {n('cx') - rx} {n('cy')}Z"
    if tag == "line":
        return f"M{n('x1')} {n('y1')}L{n('x2')} {n('y2')}"
    if tag == "rect":
        return arc_box(n("x"), n("y"), n("width"), n("height"), n("rx", a.get("ry", 0)))
    if tag in ("polyline", "polygon"):
        return "M" + a["points"] + ("Z" if tag == "polygon" else "")
    return ""


def convert(svg: str) -> str:
    out = []
    for el in ET.fromstring(svg):
        rec = RecordingPen()
        parse_path(to_d(el), rec)
        cur = (0, 0)
        for op, pts in rec.value:
            if op == "moveTo":
                out.append(("M", pts[0]))
            elif op == "lineTo":
                out.append(("L", pts[0]))
            elif op == "curveTo":
                out.append(("C", *pts))
            elif op == "qCurveTo":
                q, e = pts
                out.append(("C", tuple(c + 2 / 3 * (k - c) for c, k in zip(cur, q)), tuple(c + 2 / 3 * (k - c) for c, k in zip(e, q)), e))
            elif op == "closePath":
                out.append(("Z",))
            if pts:
                cur = pts[-1]
    return " ".join(c[0] + "".join(f" {round(x, 2):g} {round(y, 2):g}" for x, y in c[1:]) for c in out)


if __name__ == "__main__":
    base = "https://raw.githubusercontent.com/lucide-icons/lucide/main"
    icons = {}
    for name in NAMES:
        r = requests.get(f"{base}/icons/{name}.svg", timeout=20)
        if r.status_code == 200:
            icons[name] = convert(r.text)
        else:
            print("missing:", name)
    folder = Path(__file__).resolve().parents[1] / "assets"
    (folder / "icons.json").write_text(json.dumps(icons, indent=0), encoding="utf-8", newline="\n")
    (folder / "icons-LICENSE.txt").write_text(requests.get(f"{base}/LICENSE", timeout=20).text, encoding="utf-8", newline="\n")
    print(len(icons), "icons")
