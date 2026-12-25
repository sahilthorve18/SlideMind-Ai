"""Scene -> PDF (reportlab). Same scene as the PPTX writer, so the PDF matches the deck."""
import io
import math

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

from . import fit as F
from . import fonts, icons, images

PT = 72.0


def _line_width(s, family, bold, italic, size):
    return fonts.width_em(s, family, bool(bold), bool(italic)) * size


def _draw_line(c, x, y, s, family, bold, italic, size):
    """One line, piece by piece: each piece is in a font that has its characters."""
    for f, piece in fonts.runs(s, family):
        name = fonts.pdf_font(f, bool(bold), bool(italic))
        c.setFont(name, size)
        c.drawString(x, y, fonts.shaped(piece, name, size) if fonts.is_shaped(f) else piece)
        x += _line_width(piece, f, bold, italic, size)


def _label(c, x, y, s, p, size, align="l", bold=False):
    family = p.get("font") or fonts.SANS
    w = _line_width(s, family, bold, False, size)
    _draw_line(c, x - (w if align == "r" else w / 2 if align == "c" else 0), y, s, family, bold, False, size)


def _col(h):
    return HexColor("#" + h)


def scenes_to_pdf(scenes: list[dict], title: str, owner_user_id: str | None = None) -> bytes:
    buf = io.BytesIO()
    H = (scenes[0].get("h", 7.5) if scenes else 7.5) * PT
    c = canvas.Canvas(buf, pagesize=(13.333 * PT, H))
    c.setTitle(title[:200])
    for sc in scenes:
        c.setFillColor(_col(sc["bg"]))
        c.rect(0, 0, 13.333 * PT, H, stroke=0, fill=1)
        for p in sc["items"]:
            k = p["k"]
            if k in ("rect", "ellipse"):
                x, y, w, h = p["x"] * PT, H - (p["y"] + p["h"]) * PT, p["w"] * PT, p["h"] * PT
                c.saveState()
                if p.get("fill"):
                    c.setFillColor(_col(p["fill"]))
                    # after setFillColor: reportlab resets the fill alpha to the colour's own (opaque) alpha
                    c.setFillAlpha(p.get("alpha", 1))
                if p.get("line"):
                    c.setStrokeColor(_col(p["line"]))
                    c.setLineWidth(p.get("lw", 1))
                fl, st = 1 if p.get("fill") else 0, 1 if p.get("line") else 0
                if k == "ellipse":
                    c.ellipse(x, y, x + w, y + h, stroke=st, fill=fl)
                elif p.get("r", 0) > 0.001:
                    c.roundRect(x, y, w, h, min(p["r"] * PT, min(w, h) / 2), stroke=st, fill=fl)
                else:
                    c.rect(x, y, w, h, stroke=st, fill=fl)
                c.restoreState()
            elif k == "line":
                c.saveState()
                c.setStrokeColor(_col(p["color"]))
                c.setFillColor(_col(p["color"]))
                c.setLineWidth(p.get("lw", 1.5))
                if p.get("dash"):
                    c.setDash(5, 4)
                x1, y1, x2, y2 = p["x1"] * PT, H - p["y1"] * PT, p["x2"] * PT, H - p["y2"] * PT
                c.line(x1, y1, x2, y2)
                if p.get("arrow"):
                    c.setDash()
                    ang = math.atan2(y2 - y1, x2 - x1)
                    a = 8
                    path = c.beginPath()
                    path.moveTo(x2, y2)
                    path.lineTo(x2 - a * math.cos(ang - 0.45), y2 - a * math.sin(ang - 0.45))
                    path.lineTo(x2 - a * math.cos(ang + 0.45), y2 - a * math.sin(ang + 0.45))
                    path.close()
                    c.drawPath(path, stroke=0, fill=1)
                c.restoreState()
            elif k == "text":
                family, bold, italic = p.get("font") or fonts.SANS, p.get("bold"), p.get("italic")
                size = p["size"]
                lines = F.wrap(p["text"], p["w"] + 0.01, size, bold, family)
                lh = size * 1.2
                total = lh * len(lines)
                top = H - p["y"] * PT
                if p.get("valign") == "m":
                    top -= (p["h"] * PT - total) / 2
                elif p.get("valign") == "b":
                    top -= p["h"] * PT - total
                c.setFillColor(_col(p["color"]))
                for i, ln in enumerate(lines):
                    yy = top - lh * (i + 1) + size * 0.28
                    xx = p["x"] * PT
                    wd = _line_width(ln, family, bold, italic, size)
                    if p.get("align") == "c":
                        xx += (p["w"] * PT - wd) / 2
                    elif p.get("align") == "r":
                        xx += p["w"] * PT - wd
                    _draw_line(c, xx, yy, ln, family, bold, italic, size)
            elif k == "icon":
                c.saveState()
                c.setStrokeColor(_col(p["color"]))
                c.setLineWidth(p["lw"])
                c.setLineCap(1)
                c.setLineJoin(1)
                u = p["w"] * PT / 24
                path = c.beginPath()
                for cmd in icons.commands(p["d"]):
                    pts = [(p["x"] * PT + v * u) if i % 2 == 0 else (H - p["y"] * PT - v * u) for i, v in enumerate(cmd[1:])]
                    {"M": path.moveTo, "L": path.lineTo, "C": path.curveTo, "Z": path.close}[cmd[0]](*pts)
                c.drawPath(path, stroke=1, fill=0)
                c.restoreState()
            elif k == "image":
                raw = images.image_bytes(p.get("src"), owner_user_id=owner_user_id)
                conv = images.to_png_or_jpeg(raw, p.get("max_px")) if raw else None
                if not conv:
                    continue
                from reportlab.lib.utils import ImageReader
                data, iw, ih = conv
                x, y, w, h = p["x"] * PT, H - (p["y"] + p["h"]) * PT, max(p["w"] * PT, 1.0), max(p["h"] * PT, 1.0)
                c.saveState()
                if p.get("fit") == "contain":
                    sc_ = min(w / max(iw, 1), h / max(ih, 1))
                    dw, dh = iw * sc_, ih * sc_
                    dx = x + (w - dw) / 2
                    dy = y + (h - dh) / 2
                    c.drawImage(ImageReader(io.BytesIO(data)), dx, dy, dw, dh, mask="auto")
                else:
                    sc_ = max(w / max(iw, 1), h / max(ih, 1))
                    dw, dh = iw * sc_, ih * sc_
                    pth = c.beginPath()
                    if p.get("r", 0) > 0.001:
                        pth.roundRect(x, y, w, h, min(p["r"] * PT, min(w, h) / 2))
                    else:
                        pth.rect(x, y, w, h)
                    c.clipPath(pth, stroke=0, fill=0)
                    fy = float(p.get("fy", 0.5))  # share of the vertical overflow cut from the top
                    c.drawImage(ImageReader(io.BytesIO(data)), x - (dw - w) / 2, y - (dh - h) * (1 - fy), dw, dh, mask="auto")
                c.restoreState()
            elif k == "chart":
                _chart(c, p, H)
        c.showPage()
    c.save()
    return buf.getvalue()


def _chart(c, p, H):
    x, y, w, h = p["x"] * PT, H - (p["y"] + p["h"]) * PT, p["w"] * PT, p["h"] * PT
    labels, series, cols = p["labels"], p["series"], p["colors"]
    fg = _col(p["fg"])
    n = len(labels)
    if p["kind"] in ("pie", "donut"):
        vals = series[0]["values"]
        tot = sum(vals) or 1
        r = min(w * 0.5, h) / 2 - 8
        cx, cy = x + r + 10, y + h / 2
        ang = 90
        for i, v in enumerate(vals):
            sweep = 360 * v / tot
            c.setFillColor(_col(cols[i % len(cols)]))
            c.setStrokeColor(_col(p["bg"]))
            c.wedge(cx - r, cy - r, cx + r, cy + r, ang - sweep, sweep, stroke=1, fill=1)
            ang -= sweep
        if p["kind"] == "donut":
            c.setFillColor(_col(p["bg"]))
            c.circle(cx, cy, r * 0.55, stroke=0, fill=1)
        for i, l in enumerate(labels):
            yy = y + h - 24 - i * 20
            c.setFillColor(_col(cols[i % len(cols)]))
            c.rect(x + 2 * r + 40, yy, 11, 11, stroke=0, fill=1)
            c.setFillColor(fg)
            _label(c, x + 2 * r + 58, yy + 1, f"{l}  {vals[i]:g}", p, 13)
        return
    import math
    allv = [v for s in series for v in s["values"]]
    vmax, vmin = max(allv + [0]), min(allv + [0])
    # round axis ticks (0, 5, 10 ... rather than 1.725, 3.45 ...)
    raw = ((vmax - vmin) or 1) / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw - 1e-12)
    vmin, vmax = math.floor(vmin / step) * step, math.ceil(vmax / step) * step
    span = (vmax - vmin) or 1
    named = [s for s in series if s.get("name")]
    legend_h = 18 if len(series) > 1 and named else 0
    left, bottom = x + 38, y + 26
    cw, ch = w - 48, h - 40 - legend_h
    if legend_h:
        lx = left
        for si, s in enumerate(series):
            c.setFillColor(_col(cols[si % len(cols)]))
            c.rect(lx, y + h - 13, 10, 10, stroke=0, fill=1)
            c.setFillColor(fg)
            name = s.get("name") or f"Series {si + 1}"
            _label(c, lx + 15, y + h - 12, name, p, 11)
            lx += 15 + _line_width(name, p.get("font") or fonts.SANS, False, False, 11) + 18
    c.setStrokeColor(_col(p["grid"]))
    c.setLineWidth(0.6)
    c.setFillColor(fg)
    ticks = int(round(span / step))
    for g in range(ticks + 1):
        gy = bottom + ch * g / max(ticks, 1)
        c.line(left, gy, left + cw, gy)
        _label(c, left - 5, gy - 3, f"{vmin + step * g:g}", p, 11, "r")
    slot = cw / n
    zero = bottom + ch * (0 - vmin) / span
    for si, s in enumerate(series):
        col = _col(cols[si % len(cols)])
        if p["kind"] == "line":
            c.setStrokeColor(col)
            c.setLineWidth(3)
            pts = [(left + slot * (i + 0.5), bottom + ch * (v - vmin) / span) for i, v in enumerate(s["values"])]
            for a, b in zip(pts, pts[1:]):
                c.line(a[0], a[1], b[0], b[1])
            c.setFillColor(col)
            for px, py in pts:
                c.circle(px, py, 4, stroke=0, fill=1)
        else:
            bw = slot * 0.7 / len(series)
            c.setFillColor(col)
            for i, v in enumerate(s["values"]):
                bx = left + slot * i + slot * 0.15 + bw * si
                by = bottom + ch * (min(v, 0) - vmin) / span
                c.rect(bx, by, bw, ch * abs(v) / span, stroke=0, fill=1)
                if len(series) == 1:
                    c.setFillColor(fg)
                    _label(c, bx + bw / 2, bottom + ch * (v - vmin) / span + 4, f"{v:g}", p, 12, "c", True)
                    c.setFillColor(col)
    c.setFillColor(fg)
    for i, l in enumerate(labels):
        size = 12
        while size > 8 and _line_width(l, p.get("font") or fonts.SANS, False, False, size) > slot * 0.96:
            size -= 1
        while len(l) > 4 and _line_width(l, p.get("font") or fonts.SANS, False, False, size) > slot * 0.96:
            l = l.rstrip("…")[:-1].rstrip() + "…"
        _label(c, left + slot * (i + 0.5), y + 8, l, p, size, "c")
