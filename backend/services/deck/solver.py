"""Layout solver: slide spec + theme tokens -> a *scene* (positioned drawing primitives, inches, 13.333x7.5).

One scene feeds the PPTX writer, the PDF writer and the React preview, so they cannot drift apart.
Primitives: rect, ellipse, text, line, image, chart. Every primitive may carry `g` (block group id) so
the PPTX writer can animate a whole block at once.
"""
import math
from dataclasses import dataclass, field

from . import fit as F
from .blocks import SMALL, WIDE, normalize_blocks
from .icons import all_icons
from .tokens import Theme, _mix, font_kind, resolve_theme

W, H = 13.333, 7.5


@dataclass
class Ctx:
    t: Theme
    idx: int = 0
    total: int = 1
    deck_title: str = ""
    items: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    gid: int = 0
    rail_slot: tuple | None = None
    source_note: str = ""

    def add(self, p):
        p.setdefault("g", self.gid)
        self.items.append(p)


# ---------------------------------------------------------------- primitives
def rect(c, x, y, w, h, fill=None, line=None, lw=1.0, radius=0.0, alpha=1.0, shadow=False):
    c.add({"k": "rect", "x": x, "y": y, "w": w, "h": h, "fill": fill, "line": line, "lw": lw, "r": radius, "alpha": alpha, "shadow": shadow})


def ellipse(c, x, y, w, h, fill=None, line=None, lw=1.0, alpha=1.0):
    c.add({"k": "ellipse", "x": x, "y": y, "w": w, "h": h, "fill": fill, "line": line, "lw": lw, "alpha": alpha})


def line(c, x1, y1, x2, y2, color, lw=1.5, arrow=False, dash=False):
    c.add({"k": "line", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "color": color, "lw": lw, "arrow": arrow, "dash": dash})


def text(c, x, y, w, h, s, size, color, bold=False, italic=False, align="l", valign="t", font=None, upper=False, role=""):
    if not s:
        return
    c.add({"k": "text", "x": x, "y": y, "w": w, "h": h, "text": s.upper() if upper else s, "size": size, "color": color, "bold": bold,
           "italic": italic, "align": align, "valign": valign, "font": font or c.t.font_body, **({"role": role} if role else {})})


def fit_text(c, x, y, w, h, s, max_size, min_size, color, bold=False, italic=False, align="l", valign="t", font=None,
             serif=None, upper=False, role="body"):
    """Place text sized to fit the box. Never goes below min_size: truncates at a word boundary instead."""
    if not s:
        return 0.0
    font = font or c.t.font_body
    serif = font_kind(font) if serif is None else serif
    display_s = str(s).upper() if upper else str(s)
    size, lines, over = F.fit(display_s, w, h, max_size, min_size, bold, serif)
    if over and role != "title":
        # smaller type reads better than a sentence cut off with an ellipsis
        floor = max(10.5, min_size - 6)
        if floor < min_size:
            size, lines, over = F.fit(display_s, w, h, min_size, floor, bold, serif)
    if over:
        display_s = F.truncate_to_fit(display_s, w, h, size, bold, serif)
        c.warnings.append(f"text truncated at minimum size: {str(s)[:40]}")
        lines = F.wrap(display_s, w, size, bold, serif)
    used = F.height_in(len(lines), size)
    box_h = min(h, used + 0.04) if valign == "t" else h
    text(c, x, y, w, box_h, display_s, size, color, bold, italic, align, valign, font, upper=False, role="title" if role == "slide_title" else "")
    return used


def icon(c, x, y, size, name, color, lw=2.0):
    """A line icon; `d` is its path on a 24x24 grid."""
    d = all_icons().get(name)
    if d:
        c.add({"k": "icon", "x": x, "y": y, "w": size, "h": size, "d": d, "color": color, "lw": lw, "name": name})


def card(c, x, y, w, h, style=None, tint=False):
    """Draw a card container; returns (text colour, muted colour, inner padding)."""
    t = c.t
    st = style or t.comp.card_style
    pad = 0.22
    if st == "filled":
        rect(c, x, y, w, h, fill=t.card, line=t.border, lw=0.75, radius=t.radius)
        return t.title, t.body, pad
    if st == "outline":
        rect(c, x, y, w, h, fill=None, line=t.title if not t.dark else t.accent, lw=1.5, radius=t.radius)
        return t.title, t.body, pad
    if st == "underline":
        line(c, x, y, x + w, y, t.accent, 3)
        return t.title, t.body, pad
    if st == "accent":
        rect(c, x, y, w, h, fill=t.accent, radius=t.radius)
        return t.on_accent, t.on_accent, pad
    rect(c, x, y, w, h, fill=t.card, line=t.accent2, lw=1, radius=t.radius, alpha=0.85)  # glass
    return t.title, t.body, pad


# ---------------------------------------------------------------- block renderers
def r_headline(c, b, r):
    x, y, w, h = r
    t = c.t
    s, lines, _ = F.fit(b["text"], w, h - (0.5 if b.get("sub") else 0.2), 40, 28, True, t.title_serif)
    used = fit_text(c, x, y, w, h - (0.5 if b.get("sub") else 0.2), b["text"], 40, 28, t.title, True, font=t.font_title, valign="m")
    rect(c, x, y + h - 0.12, 1.0, 0.06, fill=t.accent)
    if b.get("sub"):
        text(c, x, y + h - 0.55, w, 0.4, b["sub"], 14, t.muted)


def _one_line_size(s, w, max_size, min_size, serif, h=None):
    """Largest size at which `s` fits on ONE line of width w (and height h). Big numbers must never wrap."""
    size = float(max_size)
    if h:
        size = min(size, h * 72.0 / 1.2)
    # 12% safety margin: digits and capitals run wider than the average glyph the estimate is based on,
    # and a number that wraps collides with its label
    while size > min_size and F.text_width_in(s, size, True, serif) > w * 0.88:
        size -= 1
    return max(size, float(min_size))


def r_stat_row(c, b, r):
    x, y, w, h = r
    t = c.t
    items = b["items"]
    n = len(items)
    if n == 1 and h >= 2.4 and w >= 4.2:
        r_stat(c, items[0], r)
        return
    gap = 0.3 * t.comp.gap
    cw = (w - gap * (n - 1)) / n
    if cw < 2.6:  # narrow area: one stat per row, the number large on top and its label beneath
        rh = min((h - gap * (n - 1)) / n, 1.9)
        oy = y + (h - (rh * n + gap * (n - 1))) / 2
        pad = 0.22
        iw = w - 2 * pad
        vh = min(0.85, rh * 0.5)
        # one shared value size, so the column of numbers reads as a set
        vsize = min(_one_line_size(it["value"], iw, 48, 22, t.title_serif, vh) for it in items)
        for i, it in enumerate(items):
            ry = oy + i * (rh + gap)
            tc, mc, pad = card(c, x, ry, w, rh)
            vc = tc if t.comp.card_style == "accent" else t.accent
            text(c, x + pad, ry + 0.1, iw, vh, it["value"], vsize, vc, True, font=t.font_title, valign="m")
            ly = ry + 0.1 + vh + 0.02
            room = ry + rh - 0.1 - ly
            has_note = bool(it.get("note")) and room >= 0.8
            used = fit_text(c, x + pad, ly, iw, max(room * (0.55 if has_note else 1.0), 0.26), it["label"], 18, 13, tc, True)
            if has_note:
                ny = ly + max(used, 0.26) + 0.03
                fit_text(c, x + pad, ny, iw, max(ry + rh - 0.08 - ny, 0.22), it["note"], 14, 12, mc)
        return
    noted = any(it.get("note") for it in items)
    ch = min(h, 3.3 if noted else 2.6)
    y0 = y + (h - ch) * 0.3
    pad = 0.22
    iw = cw - 2 * pad
    vh = min(1.3, ch * 0.44)
    vsize = min(_one_line_size(it["value"], iw, 66, 28, t.title_serif, vh) for it in items)
    for i, it in enumerate(items):
        cx = x + i * (cw + gap)
        tc, mc, pad = card(c, cx, y0, cw, ch)
        vc = tc if t.comp.card_style == "accent" else t.accent
        text(c, cx + pad, y0 + 0.16, iw, vh, it["value"], vsize, vc, True, font=t.font_title, valign="m")
        ly = y0 + 0.16 + vh + 0.06
        room = y0 + ch - 0.16 - ly           # everything below the number stays inside the card
        has_note = bool(it.get("note")) and room >= 0.95
        lab_room = room * 0.56 if has_note else room
        used = fit_text(c, cx + pad, ly, iw, max(lab_room, 0.28), it["label"], 22, 14, tc, True)
        if has_note:
            ny = ly + max(used, 0.28) + 0.06
            fit_text(c, cx + pad, ny, iw, max(y0 + ch - 0.14 - ny, 0.24), it["note"], 16, 12, mc)


def r_steps(c, b, r):
    x, y, w, h = r
    t = c.t
    items = b["items"]
    n = len(items)
    cols = n if n <= 4 else 3
    rows = math.ceil(n / cols)
    gap = 0.3 * t.comp.gap
    cw = (w - gap * (cols - 1)) / cols
    rh = h / rows
    shift = max(0.0, (h - 3.2) * 0.25) if rows == 1 else 0.0
    for i, it in enumerate(items):
        col, row = i % cols, i // cols
        cx, cy = x + col * (cw + gap), y + row * rh + shift
        compact = rh < 2.8          # a short band (steps above a stat row): smaller marker, one-line titles
        tall = rh >= 3.6 and cw >= 2.6
        d = 0.46 if compact else (0.8 if tall else 0.62)
        outline = t.comp.number_style == "outline"
        if col < cols - 1 and i < n - 1:
            line(c, cx + d + 0.1, cy + d / 2, cx + cw + gap - 0.05, cy + d / 2, t.border if not t.dark else t.muted, 1.5)
        ellipse(c, cx, cy, d, d, fill=None if outline else t.accent, line=t.accent if outline else None, lw=2)
        text(c, cx, cy, d, d, str(i + 1) if t.comp.number_style != "plain" else f"{i + 1:02d}",
             (20 if t.comp.number_style != "plain" else 16) - (4 if compact else 0),
             t.accent if outline else t.on_accent, True, align="c", valign="m")
        if t.comp.number_style == "plain":
            ellipse(c, cx, cy, d, d, fill=None, line=t.accent, lw=1.5)
        t_max = 20 if compact else (28 if tall else 22)
        one = _one_line_size(it["title"], cw - 0.1, t_max, 15 if compact else 17, t.title_serif)
        if F.text_width_in(it["title"], one, True, t.title_serif) <= (cw - 0.1) * 0.9:
            t_max = one             # a title that fits on one line slightly smaller leaves the body its room
        used = fit_text(c, cx, cy + d + 0.12, cw - 0.1, 0.95, it["title"], t_max, min(18, t_max), t.title, True, font=t.font_title)
        if it.get("body"):
            top = cy + d + (0.16 if compact else 0.2) + max(used, 0.3 if compact else 0.35)
            fit_text(c, cx, top, cw - 0.1, rh - (top - cy) - 0.1, it["body"], 16 if compact else (22 if tall else 20), 14, t.body)


def _layers(nodes, edges):
    ids = [n["id"] for n in nodes]
    out = {i: [] for i in ids}
    for e in edges:
        out[e["from"]].append(e["to"])
    state, back = {}, set()

    def dfs(u):
        state[u] = 1
        for v in out[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif state.get(v) is None:
                dfs(v)
        state[u] = 2

    indeg = {i: 0 for i in ids}
    for e in edges:
        indeg[e["to"]] += 1
    for s in [i for i in ids if indeg[i] == 0] + ids:
        if state.get(s) is None:
            dfs(s)
    layer = {i: 0 for i in ids}
    for _ in range(len(ids)):
        for e in edges:
            if (e["from"], e["to"]) not in back and layer[e["to"]] < layer[e["from"]] + 1:
                layer[e["to"]] = layer[e["from"]] + 1
    return layer


def r_diagram(c, b, r):
    x, y, w, h = r
    t = c.t
    nodes, edges = b["nodes"], b["edges"]
    cap_h = 0.45 if b.get("caption") else 0.0
    h -= cap_h
    layer = _layers(nodes, edges)
    L = max(layer.values()) + 1
    pos = {}
    if len(nodes) > 3 and (L > 5 or (w - 0.55 * (L - 1)) / L < 2.0):  # too wide: snake into two rows
        half = math.ceil(len(nodes) / 2)
        for i, n in enumerate(nodes):
            pos[n["id"]] = (i % half, i // half)
        ncols, nrows = half, 2
    else:
        rowcount = {}
        for n in nodes:
            col = layer[n["id"]]
            pos[n["id"]] = (col, rowcount.get(col, 0))
            rowcount[col] = rowcount.get(col, 0) + 1
        ncols, nrows = L, max(rowcount.values())
    has_detail = any(n["detail"] for n in nodes)
    back_room = 0.55
    gx = (0.8 if any(e.get('label') for e in edges) else 0.55) * t.comp.gap if ncols > 1 else 0
    if ncols > 1 and any(e.get("label") for e in edges):
        # the gap must hold the longest arrow label, as long as nodes stay at least 2in wide
        longest = max(F.text_width_in(e["label"], 12) for e in edges if e.get("label")) + 0.35
        gx = max(gx, min(longest, (w - 2.0 * ncols) / (ncols - 1)))
    few = len(nodes) <= 3      # a short chain gets bigger boxes and type instead of floating in empty space
    nw = min(4.3 if few else 3.4, (w - gx * (ncols - 1)) / ncols)
    nh_max = (2.3 if nrows == 1 else 1.5) if has_detail else 1.1
    gy = 0.45
    nh = min(nh_max, (h - back_room - gy * (nrows - 1)) / nrows)
    total_w = nw * ncols + gx * (ncols - 1)
    total_h = nh * nrows + gy * (nrows - 1)
    ox, oy = x + (w - total_w) / 2, y + (h - back_room - total_h) / 2 + 0.1
    box = {}
    for n in nodes:
        col, row = pos[n["id"]]
        bx, by = ox + col * (nw + gx), oy + row * (nh + gy)
        box[n["id"]] = (bx, by, nw, nh)
    ecol = t.accent if not t.dark else t.accent
    for e in edges:
        a, bb = box[e["from"]], box[e["to"]]
        ca, ra = pos[e["from"]]
        cb, rb = pos[e["to"]]
        ax, ay = a[0] + a[2], a[1] + a[3] / 2
        tx, ty = bb[0], bb[1] + bb[3] / 2
        label_at = None
        if rb > ra and cb <= ca:  # wrap to next row
            ym = a[1] + a[3] + gy / 2
            sx, sy = a[0] + a[2] / 2, a[1] + a[3]
            ex, ey = bb[0] + bb[2] / 2, bb[1]
            line(c, sx, sy, sx, ym, ecol, 2)
            line(c, sx, ym, ex, ym, ecol, 2)
            line(c, ex, ym, ex, ey, ecol, 2, arrow=True)
            label_at = ((sx + ex) / 2, ym)
        elif cb < ca or rb < ra or (cb == ca and rb == ra):  # back/upward edge: routed under the rows, clear of other nodes
            yb = oy + total_h + 0.28
            sx, ex = a[0] + a[2] / 2, bb[0] + bb[2] / 2
            line(c, sx, a[1] + a[3], sx, yb, ecol, 2, dash=True)
            line(c, sx, yb, ex, yb, ecol, 2, dash=True)
            line(c, ex, yb, ex, bb[1] + bb[3], ecol, 2, dash=True, arrow=True)
            label_at = ((sx + ex) / 2, yb)
        elif cb == ca:  # same column, stacked
            sx = a[0] + a[2] / 2
            if rb > ra:
                line(c, sx, a[1] + a[3], sx, bb[1], ecol, 2, arrow=True)
            else:
                line(c, sx, a[1], sx, bb[1] + bb[3], ecol, 2, arrow=True)
            label_at = (sx, (a[1] + a[3] + bb[1]) / 2)
        elif rb == ra:
            line(c, ax, ay, tx, ty, ecol, 2, arrow=True)
            label_at = ((ax + tx) / 2, ay)
        else:
            xm = (ax + tx) / 2
            line(c, ax, ay, xm, ay, ecol, 2)
            line(c, xm, ay, xm, ty, ecol, 2)
            line(c, xm, ty, tx, ty, ecol, 2, arrow=True)
            label_at = (xm, (ay + ty) / 2)
        if e.get("label") and label_at:
            lw_ = F.text_width_in(e["label"], 12) + 0.2
            rect(c, label_at[0] - lw_ / 2, label_at[1] - 0.3, lw_, 0.24, fill=t.bg, radius=0.04)
            text(c, label_at[0] - lw_ / 2, label_at[1] - 0.3, lw_, 0.24, e["label"], 12, t.muted, bold=True, align="c", valign="m")
    pad_ = 0.18 if few and nh > 1.4 else 0.1
    shared = min(_one_line_size(n["label"], nw - 2 * pad_, 24 if few else 20, 13, t.title_serif) for n in nodes) if has_detail else None
    for i, n in enumerate(nodes):
        bx, by, bw, bh = box[n["id"]]
        tc, mc, pad = card(c, bx, by, bw, bh, style="filled" if t.comp.card_style in ("underline",) else None)
        if t.comp.card_style == "underline":
            rect(c, bx, by, bw, bh, fill=t.card, line=t.border, lw=0.75, radius=t.radius)
            rect(c, bx, by, 0.07, bh, fill=t.accent)
            tc, mc = t.title, t.body
        p = 0.1
        lab_h = bh - 2 * p if not n["detail"] else min(0.7, bh * 0.5)
        p = 0.18 if few and bh > 1.4 else 0.1
        lab_max = 24 if few else 20
        if shared:
            lab_max = shared
        if n["detail"]:   # label and detail are centred in the box as one unit
            lh_ = F.height_in(1, lab_max)
            deepest = 0.0   # the longest detail decides, so all labels stay on one line across the row
            for m in nodes:
                if m["detail"]:
                    ds, dl, _ = F.fit(m["detail"], bw - 2 * p, max(bh - 2 * p - lh_ - 0.08, 0.3), 19 if few else 16, 14, False, t.font_body)
                    deepest = max(deepest, F.height_in(len(dl), ds))
            by += max(0.0, (bh - 2 * p - lh_ - 0.08 - deepest) / 2)
            bh = box[n["id"]][1] + box[n["id"]][3] - by
        used = fit_text(c, bx + p, by + p, bw - 2 * p, lab_h, n["label"], lab_max, min(18, lab_max), tc, True, align="c",
                        valign="m" if not n["detail"] else "t", font=t.font_title)
        if n["detail"]:
            top = by + p + max(used, 0.3) + 0.06
            fit_text(c, bx + p, top, bw - 2 * p, bh - (top - by) - p, n["detail"], 19 if few else 16, 14, mc, align="c")
    if b.get("caption"):
        text(c, x, y + h + 0.05, w, 0.35, b["caption"], 12, t.muted, italic=True)


def r_timeline(c, b, r):
    x, y, w, h = r
    t = c.t
    items = b["items"]
    n = len(items)
    cw = w / n
    ym = y + h / 2
    line(c, x, ym, x + w, ym, t.border if not t.dark else t.muted, 3)
    tw = min(3.6, cw * 1.7)
    for i, it in enumerate(items):
        cx = x + cw * (i + 0.5)
        above = i % 2 == 0
        ellipse(c, cx - 0.16, ym - 0.16, 0.32, 0.32, fill=t.accent, line=t.bg, lw=3)
        bx = min(max(cx - tw / 2, x), x + w - tw)
        room = h / 2 - 0.55
        if above:
            line(c, cx, ym - 0.16, cx, ym - 0.45, t.accent, 1.5)
        else:
            line(c, cx, ym + 0.16, cx, ym + 0.45, t.accent, 1.5)
        big = n <= 4 and cw >= 2.4
        paras = []
        if it["when"]:
            paras.append((it["when"], 26 if big else 20, 18, t.accent, True, t.font_title))
        paras.append((it["title"], 22 if big else 20, 18, t.title, True, t.font_title))
        if it["body"]:
            paras.append((it["body"], 18 if big else 16, 14, t.body, False, t.font_body))
        # measure paragraph heights to stack them
        # the date, title and body share `room` between them: shrink all three together until the stack fits,
        # otherwise it runs off the top of the slide or into whatever sits below
        for k in range(9):
            sizes = []
            for s, mx, mn, col, bd, fnt in paras:
                lo = max(mn - 1.5 * k, 10.5)
                sz, lines, _ = F.fit(s, tw, room, max(mx - 1.5 * k, lo), lo, bd, font_kind(fnt))
                sizes.append((s, sz, F.height_in(len(lines), sz), col, bd, fnt))
            tot = sum(z[2] for z in sizes) + 0.05 * (len(sizes) - 1)
            if tot <= room + 0.3:
                break
        cy = (ym - 0.5 - tot) if above else (ym + 0.5)
        al = "c"
        for s, sz, hh, col, bd, fnt in sizes:
            text(c, bx, cy, tw, hh + 0.04, s, sz, col, bd, align=al, font=fnt)
            cy += hh + 0.05


def r_table(c, b, r):
    x, y, w, h = r
    t = c.t
    hdr, rows = b["headers"], b["rows"]
    nc = len(hdr)
    first = 0.34 if nc >= 3 else 0.5
    widths = [w * first] + [w * (1 - first) / (nc - 1)] * (nc - 1)
    rh = min(0.9, h / (len(rows) + 1))
    cx = [x + sum(widths[:i]) for i in range(nc)]
    for j, hd in enumerate(hdr):
        if j == 0 and not str(hd).strip():
            continue
        rect(c, cx[j], y, widths[j], rh, fill=t.accent if j else t.title if not t.dark else t.card, line=None)
        fit_text(c, cx[j] + 0.12, y, widths[j] - 0.24, rh, hd, 20, 16, t.on_accent if j else (t.bg if not t.dark else t.title), True, valign="m",
                 font=t.font_title)
    for i, row in enumerate(rows):
        yy = y + rh * (i + 1)
        rect(c, x, yy, w, rh, fill=t.card if i % 2 == 0 else None, line=None)
        line(c, x, yy + rh, x + w, yy + rh, t.border, 0.75)
        for j, cell in enumerate(row):
            fit_text(c, cx[j] + 0.12, yy, widths[j] - 0.24, rh, cell, 18, 14, t.title if j == 0 else t.body, j == 0, valign="m")


def r_matrix(c, b, r):
    x, y, w, h = r
    t = c.t
    lab = 0.4 if (b["x_label"] or b["y_label"]) else 0.0
    gx = 0.25
    qw, qh = (w - lab - gx) / 2, (h - lab - gx) / 2
    for i, q in enumerate(b["quadrants"]):
        qx, qy = x + lab + (i % 2) * (qw + gx), y + (i // 2) * (qh + gx)
        tc, mc, pad = card(c, qx, qy, qw, qh, style="filled" if i != 1 else "accent")
        used = fit_text(c, qx + pad, qy + pad, qw - 2 * pad, 0.9, q["title"], 22, 18, tc, True, font=t.font_title)
        if q["body"]:
            top = qy + pad + max(used, 0.35) + 0.08
            fit_text(c, qx + pad, top, qw - 2 * pad, qh - (top - qy) - pad, q["body"], 18, 14, mc)
    if b["x_label"] and b["y_label"]:
        fit_text(c, x, y + h - 0.34, w * 0.44, 0.32, "↑  " + b["y_label"], 12, 10, t.muted, upper=True)
        fit_text(c, x + w * 0.48, y + h - 0.34, w * 0.52, 0.32, b["x_label"] + "  →", 12, 10, t.muted, align="r", upper=True)
    elif b["x_label"]:
        fit_text(c, x + lab, y + h - 0.34, w - lab, 0.32, b["x_label"] + "  →", 12, 10, t.muted, align="c", upper=True)
    elif b["y_label"]:
        fit_text(c, x + lab, y + h - 0.34, w - lab, 0.32, "↑  " + b["y_label"], 12, 10, t.muted, upper=True)


def r_chart(c, b, r):
    x, y, w, h = r
    t = c.t
    top = 0.0
    if b["title"]:
        fit_text(c, x, y, w, 0.5, b["title"], 22, 18, t.title, True, font=t.font_title)
        top = 0.6
    bot = 0.35 if b["source"] else 0.0
    c.add({"k": "chart", "x": x, "y": y + top, "w": w, "h": h - top - bot, "kind": b["kind"], "labels": b["labels"],
           "series": b["series"], "unit": b["unit"], "colors": t.palette[:max(len(b["series"]), 1)] if b["kind"] not in ("pie", "donut") else t.palette,
           "fg": t.body, "grid": t.border, "bg": t.bg, "font": t.font_body, "size": 14})
    if b["source"]:
        text(c, x, y + h - 0.32, w, 0.3, "Source: " + b["source"], 12, t.muted)


def r_cards(c, b, r):
    x, y, w, h = r
    t = c.t
    items = b["items"]
    n = len(items)
    cols = n if n <= 3 else (2 if n == 4 and h > 3.6 else (4 if n == 4 else 3))
    gap = 0.28 * t.comp.gap
    if w / cols < 3.0 and n <= 4:  # narrow area: one card per row, title left / body right
        max_rh = (h - gap * (n - 1)) / n
        pad = 0.20
        if w < 4.7:   # too narrow for a title column: title above, body below, so a long word never runs into the body
            rh = max_rh
            for i, it in enumerate(items):
                cy = y + i * (rh + gap)
                tc, mc, pad = card(c, x, cy, w, rh)
                iw_ = w - 2 * pad
                badge = it.get("tag") or f"{i + 1:02d}"
                text(c, x + pad, cy + 0.10, iw_, 0.24, badge, 11, t.accent if t.comp.card_style != "accent" else t.on_accent, True, upper=True)
                t_room = min(0.75, max(rh - 0.42 - (0.45 if it["body"] else 0.0), 0.3))
                used = fit_text(c, x + pad, cy + 0.36, iw_, t_room, it["title"], 18, 13, tc, True, font=t.font_title)
                if it["body"]:
                    top = cy + 0.36 + max(used, 0.26) + 0.05
                    fit_text(c, x + pad, top, iw_, max(cy + rh - top - 0.10, 0.3), it["body"], 16, 11, mc)
            return
        tw = max(w * 0.36, 1.9)
        row_plans = []
        for it in items:
            t_sz, t_lines, _ = F.fit(it["title"], max(tw - pad, 0.8), max(max_rh - 0.38, 0.35), 22, 18, True, t.title_serif)
            t_h = F.height_in(len(t_lines), t_sz) + 0.30
            if it["body"]:
                b_sz, b_lines, _ = F.fit(it["body"], max(w - tw - 2 * pad, 1.0), max(max_rh - 0.24, 0.40), 22, 16, False, font_kind(t.font_body))
                b_h = F.height_in(len(b_lines), b_sz)
            else:
                b_h = 0.0
            need = max(t_h, b_h) + 2 * pad
            row_plans.append(max(min(max_rh, need), min(max_rh, 1.05)))
        rh = min(max_rh, max(row_plans))
        oy = y + max(0.0, (h - (rh * n + gap * (n - 1))) / 2)
        for i, it in enumerate(items):
            cy = oy + i * (rh + gap)
            tc, mc, pad = card(c, x, cy, w, rh)
            badge = it.get("tag") or f"{i + 1:02d}"
            text(c, x + pad, cy + 0.12, tw, 0.28, badge, 12, t.accent if t.comp.card_style != "accent" else t.on_accent, True, upper=True)
            fit_text(c, x + pad, cy + 0.42, tw - pad, max(rh - 0.50, 0.35), it["title"], 22, 18, tc, True, font=t.font_title)
            if it["body"]:
                fit_text(c, x + tw + pad, cy + 0.12, w - tw - 2 * pad, max(rh - 0.24, 0.40), it["body"], 22, 16, mc, valign="m")
        return

    rows = math.ceil(n / cols)
    cw = (w - gap * (cols - 1)) / cols
    max_chh = (h - gap * (rows - 1)) / rows
    pad = 0.22
    inner_w = max(cw - 2 * pad, 1.0)
    def _measure_cards(body_max_cap: float):
        out = []
        for it in items:
            t_room = min(1.25, max(max_chh - 2 * pad - (0.85 if it["body"] else 0.32), 0.45))
            t_sz, t_lines, _ = F.fit(it["title"], inner_w, t_room, 24, 18, True, t.title_serif)
            t_used = F.height_in(len(t_lines), t_sz)
            b_used = 0.0
            b_sz = 18.0
            if it["body"]:
                b_room = max(max_chh - 2 * pad - 0.38 - max(t_used, 0.32), 0.45)
                b_sz, b_lines, _ = F.fit(it["body"], inner_w, b_room, body_max_cap, 16, False, font_kind(t.font_body))
                b_used = F.height_in(len(b_lines), b_sz)
            content_h = 0.32 + max(t_used, 0.32) + (0.14 + b_used if it["body"] else 0.0)
            out.append((t_used, b_sz, b_used, content_h))
        return out

    # Baseline pass (16pt–18pt body); if cards use <60% of content height, enlarge body by up to +4pt (max 22pt) and center vertically
    plans = _measure_cards(18.0)
    with_icons = all(it.get("icon") for it in items)
    icon_h = 0.72 if with_icons and max_chh - max(p[3] for p in plans) - 2 * pad > 0.9 else 0.0
    natural_h = max(p[3] + 2 * pad + 0.16 for p in plans) + icon_h
    chh = min(max_chh, max(natural_h, min(max_chh, 1.65)))
    group_h = chh * rows + gap * (rows - 1)
    is_sparse = group_h < 0.60 * h
    if is_sparse:
        base_b = min((p[1] for p in plans), default=18.0)
        boosted_cap = min(22.0, max(16.0, base_b + 4.0))
        plans = _measure_cards(boosted_cap)
        natural_h = max(p[3] + 2 * pad + 0.16 for p in plans) + icon_h
        chh = min(max_chh, max(natural_h + 0.5, 0.62 * h / rows))
        group_h = chh * rows + gap * (rows - 1)

    oy = y + max(0.0, (h - group_h) * 0.3)
    for i, it in enumerate(items):
        cx, cy = x + (i % cols) * (cw + gap), oy + (i // cols) * (chh + gap)
        tc, mc, pad = card(c, cx, cy, cw, chh)
        _, b_fit_sz, _, content_h = plans[i]
        # Center content vertically inside card when leftover vertical space exists
        leftover = max(0.0, chh - 2 * pad - content_h - icon_h)
        top_y = cy + pad + (0.1 if leftover > 0.3 else 0.0)  # all cards start on one line, whatever their length
        if icon_h:
            icon(c, cx + pad, top_y, 0.56, it["icon"], t.accent if t.comp.card_style != "accent" else t.on_accent)
            top_y += icon_h
        badge = it.get("tag") or ("" if icon_h else f"{i + 1:02d}")
        if not badge:
            top_y -= 0.3
        text(c, cx + pad, top_y, cw - 2 * pad, 0.26, badge, 12, t.accent if t.comp.card_style != "accent" else t.on_accent, True, upper=True)
        t_avail = max(chh - (top_y - cy) - pad - (0.55 if it["body"] else 0.30), 0.40)
        used = fit_text(c, cx + pad, top_y + 0.30, cw - 2 * pad, min(1.25, t_avail), it["title"], 24, 18, tc, True, font=t.font_title)
        if it["body"]:
            body_top = top_y + 0.34 + max(used, 0.32) + 0.08
            body_h = max(chh - (body_top - cy) - pad, 0.40)
            body_cap = min(22, max(16, int(round(b_fit_sz))))
            fit_text(c, cx + pad, body_top, cw - 2 * pad, body_h, it["body"], body_cap, 16, mc)


def r_callout(c, b, r):
    x, y, w, h = r
    t = c.t
    rect(c, x, y, w, h, fill=t.card, line=t.border, lw=0.75, radius=t.radius)
    rect(c, x, y, 0.1, h, fill=t.accent)
    top = y + 0.18
    if b.get("label"):
        text(c, x + 0.35, top, w - 0.6, 0.3, b["label"], 12, t.accent, True, upper=True)
        top += 0.34
    fit_text(c, x + 0.35, top, w - 0.65, y + h - top - 0.15, b["text"], 28, 20, t.title, True, font=t.font_title, valign="m")


def r_quote(c, b, r):
    x, y, w, h = r
    t = c.t
    text(c, x, y - 0.1, 1.0, 1.2, "“", 88, t.accent, True, font=t.font_title)
    by_h = 0.4 if b.get("by") else 0
    fit_text(c, x + 1.0, y, w - 1.0, h - by_h, b["text"], 30, 20, t.title, False, True, font=t.font_title, valign="m")
    if b.get("by"):
        text(c, x + 1.0, y + h - 0.38, w - 1.0, 0.35, "— " + b["by"], 14, t.muted)


def r_bullets(c, b, r):
    """Rows separated by hairlines, all in one size; the marker sits level with the middle of its text."""
    x, y, w, h = r
    t = c.t
    items = b["items"]
    n = len(items)
    each = min(h / n, 1.35)
    iw = w - 0.45
    size = min(F.fit(s, iw, each - 0.2, 26, 16, False, t.font_body)[0] for s in items)
    for i, s in enumerate(items):
        yy = y + i * each
        if i:
            line(c, x, yy, x + w, yy, t.border, 0.75)
        rect(c, x, yy + each / 2 - 0.07, 0.14, 0.14, fill=t.accent, radius=0 if t.radius < 0.05 else 0.07)
        fit_text(c, x + 0.45, yy + 0.1, iw, each - 0.2, s, size, min(size, 16), t.title, valign="m")


def _is_masked_img(src) -> bool:
    return isinstance(src, dict) and bool(src.get("mask"))


def _add_image(c, src, x, y, w, h, framed=False, alt=""):
    t = c.t
    masked = _is_masked_img(src)
    p = {
        "k": "image",
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "src": src,
        "alt": alt or (src.get("alt", "") if isinstance(src, dict) else ""),
        "r": 0 if masked else (t.radius if framed else 0),
        "line": None if masked else (t.border if framed else None),
        "fy": 0.36,
    }
    if masked:
        p["fit"] = "contain"
    c.add(p)


def r_image(c, b, r, style=None):
    x, y, w, h = r
    w, h = max(w, 0.1), max(h, 0.1)
    t = c.t
    cap = 0.34 if b.get("caption") and h > 0.6 else 0
    st = style or t.comp.image_style
    _add_image(c, b["src"], x, y, w, max(h - cap, 0.1), framed=(st == "framed"), alt=b.get("alt", ""))
    if cap:
        text(c, x, y + h - cap + 0.04, w, 0.3, b["caption"], 12, t.muted, italic=True)


def r_stat(c, b, r):
    """One number that matters: as large as the space allows, on the slide itself, with its meaning beside or under it."""
    x, y, w, h = r
    t = c.t
    if h < 2.4 or w < 4.2:
        r_stat_row(c, {"items": [b]}, r)
        return
    beside = w >= 9.0 and F.text_width_in(b["value"], 110, True, t.font_title) <= w * 0.6
    vw = w * 0.6 if beside else w
    vh = min(h, 2.6) if beside else h * 0.52
    size = _one_line_size(b["value"], vw, 150, 40, t.title_serif, vh)
    vw = min(vw, F.text_width_in(b["value"], size, True, t.font_title) + 0.15)
    top = y + (h - vh) * 0.38 if beside else y + h * 0.04
    text(c, x, top, vw, vh, b["value"], size, t.accent, True, font=t.font_title, valign="m")
    if beside:
        lx = x + vw + 0.45
        rect(c, lx, top + vh * 0.2, 0.06, vh * 0.6, fill=t.accent2)
        lx, lw = lx + 0.35, w - vw - 0.8
        used = F.height_in(len(F.fit(b["label"], lw, vh * 0.55, 30, 18, True, t.font_body)[1]), F.fit(b["label"], lw, vh * 0.55, 30, 18, True, t.font_body)[0])
        nh = vh * 0.4 if b.get("note") else 0
        ly = top + max(0.0, (vh - used - (0.12 + min(nh, 0.7) if nh else 0)) / 2)
        got = fit_text(c, lx, ly, lw, vh * 0.55, b["label"], 30, 18, t.title, True)
        if nh:
            fit_text(c, lx, ly + got + 0.12, lw, nh, b["note"], 20, 14, t.muted)
        return
    ly = top + vh + 0.1
    got = fit_text(c, x, ly, w, h * 0.22, b["label"], 30, 18, t.title, True)
    if b.get("note"):
        fit_text(c, x, ly + got + 0.1, w, max(y + h - ly - got - 0.1, 0.3), b["note"], 20, 14, t.muted)


def r_sources(c, b, r):
    x, y, w, h = r
    t = c.t
    items = b["items"]
    cols = 2 if len(items) > 6 else 1
    rows = (len(items) + cols - 1) // cols
    cw, each = (w - 0.4 * (cols - 1)) / cols, min(0.72, h / rows)
    for i, s in enumerate(items):
        cx, cy = x + (i // rows) * (cw + 0.4), y + (i % rows) * each
        fit_text(c, cx, cy, cw, each * 0.52, s["title"], 16, 12, t.title, bold=True, valign="b")
        fit_text(c, cx, cy + each * 0.52, cw, each * 0.42, s["url"], 12, 9, t.muted)


def r_before_after(c, b, r):
    """Two panels: the old state quiet, the new one in the theme's accent, with an arrow between them."""
    x, y, w, h = r
    t = c.t
    stacked = w < 6.4
    gap = 0.7 if not stacked else 0.45
    pw, ph = ((w - gap) / 2, min(h, 4.4)) if not stacked else (w, (h - gap) / 2)
    y += 0 if stacked else (h - ph) * 0.3
    size = 22
    for k in ("before", "after"):
        room = ph - 1.35 if not stacked else ph - 0.95
        for p in b[k]["points"]:
            size = min(size, F.fit(p, pw - 0.95, room / len(b[k]["points"]) - 0.1, 22, 13, False, t.font_body)[0])
    for i, k in enumerate(("before", "after")):
        px, py = (x + i * (pw + gap), y) if not stacked else (x, y + i * (ph + gap))
        new = k == "after"
        rect(c, px, py, pw, ph, fill=t.accent if new else t.card, line=None if new else t.border, lw=0.75, radius=t.radius)
        tc = t.on_accent if new else t.title
        pad = 0.3
        fit_text(c, px + pad, py + pad * 0.8, pw - 2 * pad, 0.6, b[k]["title"], 28 if not stacked else 22, 16, tc, True, font=t.font_title, valign="m")
        top = py + (1.1 if not stacked else 0.85)
        rows = b[k]["points"]
        each = min((py + ph - top - 0.2) / len(rows), 0.95)
        for j, p in enumerate(rows):
            yy = top + j * each
            icon(c, px + pad, yy + each / 2 - 0.14, 0.28, "check" if new else "x", tc if new else t.muted, 2.25)
            fit_text(c, px + pad + 0.42, yy + 0.04, pw - 2 * pad - 0.42, each - 0.08, p, size, min(size, 12), tc if new else t.body, valign="m")
    if stacked:
        icon(c, x + w / 2 - 0.18, y + ph + gap / 2 - 0.18, 0.36, "arrow-down", t.accent, 2.5)
    else:
        icon(c, x + pw + gap / 2 - 0.22, y + ph / 2 - 0.22, 0.44, "arrow-right", t.accent, 2.5)


RENDER = {"before_after": r_before_after, "headline": r_headline, "stat": r_stat, "stat_row": r_stat_row, "steps": r_steps, "diagram": r_diagram, "timeline": r_timeline,
          "comparison_table": r_table, "matrix_2x2": r_matrix, "chart": r_chart, "cards": r_cards, "callout": r_callout, "quote": r_quote,
          "image": r_image, "bullets": r_bullets, "sources": r_sources}


# ---------------------------------------------------------------- arrangement
def _need_height(b, w, font=None):
    t = b["type"]
    if t == "callout":
        s, lines, _ = F.fit(b["text"], w - 0.65, 3, 26, 20, True, font)
        return F.height_in(len(lines), s) + (0.34 if b.get("label") else 0) + 0.5
    if t == "quote":
        s, lines, _ = F.fit(b["text"], w - 1.0, 3, 30, 20, False, font)
        return F.height_in(len(lines), s) + 0.5 + (0.4 if b.get("by") else 0)
    if t == "headline":
        s, lines, _ = F.fit(b["text"], w, 3, 40, 28, True, font)
        return F.height_in(len(lines), s) + (0.7 if b.get("sub") else 0.35)
    return 1.0


def _place(blocks, rect_, gap, mirror=False, font=None):
    x, y, w, h = rect_
    n = len(blocks)
    if n == 1:
        b0 = blocks[0]
        if b0["type"] in ("callout", "quote"):
            bh = min(h, max(_need_height(b0, w, font) + 0.7, 2.2))
            return [(b0, (x, y + (h - bh) * 0.4, w, bh))]
        return [(b0, rect_)]
    small = [b for b in blocks if b["type"] in SMALL]
    rest = [b for b in blocks if b["type"] not in SMALL]
    if len(small) == 1 and len(rest) == 1 and rest[0]["type"] in ("chart", "matrix_2x2") and w >= 9.0:
        # A chart with one takeaway: chart takes the height, the takeaway sits beside it (never a thin strip above)
        sw = w * 0.34
        sh = min(max(_need_height(small[0], sw, font) + 0.25, 1.6), h)
        chart_rect = (x, y, w - sw - gap, h) if not mirror else (x + sw + gap, y, w - sw - gap, h)
        small_rect = (x + w - sw, y + (h - sh) / 2, sw, sh) if not mirror else (x, y + (h - sh) / 2, sw, sh)
        return [(rest[0], chart_rect), (small[0], small_rect)]
    if small and rest:
        sh = min(max(_need_height(b, w, font) for b in small), h * 0.45)
        out = []
        if mirror:  # small block below instead of above, for compositional variety
            out += _place(rest, (x, y, w, h - sh - gap), gap, mirror, font=font)
            out += [(small[0], (x, y + h - sh, w, sh))]
            if len(small) > 1:
                out += _place(small[1:], (x, y + h - sh, w, sh), gap, font=font)
        else:
            out += [(small[0], (x, y, w, sh))]
            out += _place(rest, (x, y + sh + gap, w, h - sh - gap), gap, mirror, font=font)
        return out
    if n == 2:
        a, b = blocks
        a_wide, b_wide = a["type"] in WIDE, b["type"] in WIDE
        types = {a["type"], b["type"]}
        if types == {"stat_row", "chart"} and w >= 6.5:
            # Numbers down one side, the chart large beside them: the chart is never squeezed under the stat cards
            st, chb = (a, b) if a["type"] == "stat_row" else (b, a)
            sw = min(3.9, max(2.5, w * 0.34))
            if mirror:
                return [(chb, (x, y, w - sw - gap, h)), (st, (x + w - sw, y, sw, h))]
            return [(st, (x, y, sw, h)), (chb, (x + sw + gap, y, w - sw - gap, h))]
        if a_wide or b_wide:   # wide blocks always stack: side by side each would get half the width and become unreadable
            wt = {"steps": 0.7, "timeline": 0.9}
            wa_, wb_ = wt.get(a["type"], 1.3 if a_wide else 0.7), wt.get(b["type"], 1.3 if b_wide else 0.7)
            ha = h * wa_ / (wa_ + wb_)
            sr = min(2.3, max(1.9, h * 0.38))
            if a["type"] == "stat_row":
                ha = sr
            elif b["type"] == "stat_row":
                ha = h - sr
            return [(a, (x, y, w, ha - gap / 2)), (b, (x, y + ha + gap / 2, w, h - ha - gap / 2))]
        wa = w * (0.44 if mirror else 0.5)
        return [(a, (x, y, wa - gap / 2, h)), (b, (x + wa + gap / 2, y, w - wa - gap / 2, h))]
    if n == 3:
        if any(b["type"] in WIDE for b in blocks):
            first = blocks[0]
            top_h = h * 0.5
            return [(first, (x, y, w, top_h - gap / 2))] + _place(blocks[1:], (x, y + top_h + gap / 2, w, h - top_h - gap / 2), gap, font=font)
        cw = (w - 2 * gap) / 3
        return [(b, (x + i * (cw + gap), y, cw, h)) for i, b in enumerate(blocks)]
    cw, ch = (w - gap) / 2, (h - gap) / 2
    return [(b, (x + (i % 2) * (cw + gap), y + (i // 2) * (ch + gap), cw, ch)) for i, b in enumerate(blocks[:4])]


# ---------------------------------------------------------------- slide frames
def _ornament(c, kind, x, y, align="l"):
    t = c.t
    if kind == "rule":
        rect(c, x if align == "l" else x - 0.6, y, 1.2, 0.07, fill=t.accent)
    elif kind == "block":
        rect(c, x - 0.0, y - 0.02, 0.28, 0.28, fill=t.accent, radius=0)
    elif kind == "stripe":
        rect(c, 0, 0, 0.16, H, fill=t.accent)
    elif kind == "dots":
        for i in range(4):
            for j in range(3):
                ellipse(c, W - 1.45 + i * 0.26, 0.4 + j * 0.26, 0.09, 0.09, fill=t.accent, alpha=0.7)
    elif kind == "corner":
        rect(c, W - 1.6, 0, 1.6, 0.22, fill=t.accent)
        rect(c, W - 0.22, 0, 0.22, 1.2, fill=t.accent)


def _footer(c, light=False):
    t = c.t
    col = t.muted
    if c.source_note:  # the credit takes the deck title's place
        fit_text(c, 0.75, H - 0.5, 10.2, 0.3, c.source_note, 12, 10, col)
    else:
        text(c, 0.75, H - 0.5, 8, 0.3, c.deck_title, 12, col)
    text(c, W - 1.75, H - 0.5, 1.0, 0.3, f"{c.idx + 1} / {c.total}", 12, col, align="r")


def _frame(c, title, tagline, kicker, side_bleed=None, rail_img=False):
    """Draws the title area per theme rules; returns the content rect."""
    t = c.t
    place = t.comp.title_place
    m = 0.75
    c.gid = 0
    rect(c, 0, 0, W, H, fill=t.bg)
    if place == "rail":
        rw = 4.3
        _ornament(c, t.comp.ornament if t.comp.ornament != "rule" else "none", 0, 0)
        if kicker:
            k_used = fit_text(c, m, 0.72, rw, 0.42, kicker, 12, 10, t.accent, True, upper=t.comp.uppercase_kicker)
            t_top = 0.72 + k_used + 0.12
        else:
            t_top = 1.2
        # with a photo to place under it, the title is held to a height that leaves the photo a usable slot
        t_room = max(1.8, 4.4 - t_top) if not rail_img else max(1.8, min(4.4 - t_top, H - 1.0 - 1.9 - 0.6 - t_top))
        used = fit_text(c, m, t_top, rw, t_room, title, min(t.comp.title_max, 38), 28 if not rail_img else 24, t.title, True,
                        font=t.font_title, role="slide_title")
        yy = t_top + used + 0.25
        if t.comp.ornament == "rule":
            rect(c, m, yy, 1.0, 0.07, fill=t.accent)
            yy += 0.3
        if rail_img and H - 1.0 - yy >= 1.8:
            c.rail_slot = (m, yy + 0.05, rw, H - 1.0 - yy - 0.05)   # the photo sits under the title; content keeps its full width
        elif tagline and H - 0.75 - yy > 0.45:
            fit_text(c, m, yy, rw, H - 0.75 - yy, tagline, 18, 15, t.muted)
        _footer(c)
        return (m + rw + 0.5, 0.8, W - (m + rw + 0.5) - m, H - 1.7)
    if place == "band":
        bh = 1.65
        rect(c, 0, 0, W, bh, fill=t.accent if t.comp.card_style in ("filled", "accent") or not t.dark else t.card)
        band_col = t.on_accent if t.comp.card_style in ("filled", "accent") or not t.dark else t.title
        if t.comp.ornament == "stripe":
            rect(c, 0, bh, W, 0.06, fill=t.accent2)
        kw = 2.6 if kicker else 0.0
        title_w = W - 2 * m - (kw + 0.3 if kicker else 0.0)
        fit_text(c, m, 0.2, title_w, bh - 0.4, title, min(t.comp.title_max, 38), 28, band_col, True, font=t.font_title, valign="m", role="slide_title")
        if kicker:
            fit_text(c, W - m - kw, 0.25, kw, bh - 0.5, kicker, 12, 10, band_col, True, align="r", upper=t.comp.uppercase_kicker)
        _footer(c)
        return (m, bh + 0.45, W - 2 * m, H - bh - 1.2)

    # top or center - protect against bleed image overlap
    tx = m
    tw = W - 2 * m
    if side_bleed:
        biw, bflip = side_bleed
        tw = W - 2 * m - biw - 0.4
        if bflip:
            tx = biw + 0.5

    if (t.logo or t.comp.ornament in ("dots", "corner")) and not side_bleed and place != "center":
        tw -= 1.9 if t.logo else 1.5  # the logo or ornament sits in the top right corner
    al = "c" if place == "center" and not side_bleed else "l"
    _ornament(c, t.comp.ornament if t.comp.ornament != "rule" else "none", tx, 0.55)
    ky = 0.48
    if kicker:
        k_off = 0.4 if (t.comp.ornament == "block" and al == "l") else 0.0
        k_used = fit_text(c, tx + k_off, ky, max(tw - k_off, 1.0), 0.42, kicker, 12, 10, t.accent, True, align=al,
                          upper=t.comp.uppercase_kicker)
        title_y = max(0.85, ky + k_used + 0.08)
    else:
        title_y = 0.85
    # beside a full-height photo the title column is narrow: let it run to a third line instead of cutting it off
    used = fit_text(c, tx, title_y, tw, 1.75 if side_bleed else 1.22, title, min(t.comp.title_max, 36), 28, t.title, True, align=al, font=t.font_title, role="slide_title")
    yy = title_y + used + 0.08
    if t.comp.ornament == "rule":
        rect(c, tx if al == "l" else (W - 1.2) / 2, yy + 0.06, 1.2, 0.07, fill=t.accent)
        yy += 0.22
    if tagline and used < 0.95:
        t_used = fit_text(c, tx, yy + 0.02, tw, 0.42, tagline, 16, 13, t.muted, align=al)
        yy += t_used + 0.06
    _footer(c)
    top = max(yy + 0.3, 1.8)
    return (m, top, W - 2 * m, H - top - 0.75)


_PILL_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "in", "on", "to", "for", "with",
    "that", "this", "by", "from", "as", "is", "are", "how", "why", "what", "into",
}


def _pick_emphasis_word(words: list[str]) -> int:
    """Choose the index of one emphasised word in `words` for editorial highlight styling."""
    if len(words) <= 1:
        return 0
    candidates = []
    for idx, tok in enumerate(words):
        clean = "".join(ch for ch in tok if ch.isalpha())
        if len(clean) >= 3 and clean.lower() not in _PILL_STOPWORDS:
            candidates.append((1 if idx > 0 else 0, min(len(clean), 10), -abs(idx - len(words) // 2), idx))
    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][3]
    return min(1, len(words) - 1)


def _editorial_title_with_pill(c, tx, ty, tw, th, title: str, tcol: str, max_sz: float, min_sz: float):
    """Render an Editorial Luxury title with an italic terracotta highlight pill behind one emphasised word."""
    t = c.t
    words = str(title or "").split()
    if not words:
        return
    serif = font_kind(t.font_title)
    emp_idx = _pick_emphasis_word(words)
    px = 0.12
    gap_x = 0.06

    # Pick font size where lines wrap cleanly and leave horizontal room for the highlight pill + segment gaps
    size = float(max_sz)
    lines: list[str] = []
    while size >= min_sz:
        lines = F.wrap(title, max(tw - 0.50, 1.0), size, True, serif)
        line_h = F.height_in(1, size, spacing=1.2)
        step_y = line_h + 0.04
        tot_h = len(lines) * step_y - 0.04
        if tot_h <= th + 1e-6:
            # Verify the emphasized line fits horizontally with pill padding
            cursor = 0
            fits_pill = True
            for ln in lines:
                lw_list = ln.split()
                if cursor <= emp_idx < cursor + len(lw_list):
                    li_local = emp_idx - cursor
                    before = " ".join(lw_list[:li_local])
                    emp_tok = lw_list[li_local]
                    after = " ".join(lw_list[li_local + 1:])
                    bw = F.text_width_in(before, size, True, serif) if before else 0.0
                    ew = F.text_width_in(emp_tok, size, True, serif)
                    aw = F.text_width_in(after, size, True, serif) if after else 0.0
                    row_w = (bw + gap_x if before else 0.0) + (ew + 2 * px) + (gap_x + aw if after else 0.0)
                    if row_w > tw + 1e-6:
                        fits_pill = False
                    break
                cursor += len(lw_list)
            if fits_pill:
                break
        size -= 1.0
    else:
        size = float(min_sz)
        lines = F.wrap(title, max(tw - 0.50, 1.0), size, True, serif)

    line_h = F.height_in(1, size, spacing=1.2)
    step_y = line_h + 0.04
    tot_h = len(lines) * step_y - 0.04
    start_y = ty + max(0.0, (th - tot_h) / 2.0)

    cursor = 0
    for li, ln in enumerate(lines):
        ly = start_y + li * step_y
        lw_list = ln.split()
        has_emp = cursor <= emp_idx < cursor + len(lw_list)
        if not has_emp:
            text(c, tx, ly, tw, line_h, ln, size, tcol, bold=True, align="l", font=t.font_title)
        else:
            local_i = emp_idx - cursor
            before = " ".join(lw_list[:local_i])
            emp_tok = lw_list[local_i]
            after = " ".join(lw_list[local_i + 1:])
            bw = F.text_width_in(before, size, True, serif) if before else 0.0
            ew = F.text_width_in(emp_tok, size, True, serif)
            aw = F.text_width_in(after, size, True, serif) if after else 0.0
            pill_w = ew + 2 * px
            pill_h = line_h * 0.92
            cx = tx
            if before:
                bw_box = bw + 0.01
                text(c, cx, ly, bw_box, line_h, before, size, tcol, bold=True, align="l", font=t.font_title)
                cx += bw_box + gap_x
            pill_y = ly + (line_h - pill_h) * 0.22
            rect(c, cx, pill_y, pill_w, pill_h, fill=t.accent2, radius=pill_h * 0.48)
            text(c, cx + 0.02, ly, pill_w - 0.04, line_h, emp_tok, size, t.title, bold=True, italic=True, align="c", font=t.font_title)
            cx += pill_w + gap_x
            if after:
                aw_box = max(min(tx + tw - cx, aw + 0.12), aw + 0.01)
                text(c, cx, ly, aw_box, line_h, after, size, tcol, bold=True, align="l", font=t.font_title)
        cursor += len(lw_list)


def _title_slide(c, spec, img):
    t = c.t
    place = t.comp.title_place
    title, tag, kicker = spec["title"], spec.get("tagline", ""), spec.get("kicker", "")
    rect(c, 0, 0, W, H, fill=t.bg)

    if t.id == "editorial_luxury":
        if img:
            if kicker:
                fit_text(c, 0.9, 1.05, 7.0, 0.38, kicker, 12, 10, t.accent, True, upper=True)
            _editorial_title_with_pill(c, 0.9, 1.55, 7.1, 2.85, title, t.title, max(t.comp.title_max, 48), 32)
            rect(c, 0.9, 4.60, 1.2, 0.07, fill=t.accent)
            if tag:
                fit_text(c, 0.9, 4.90, 7.0, 1.55, tag, 22, 16, t.muted)
            _add_image(c, img, 8.45, 0.75, 4.10, H - 1.5, framed=True)
        else:
            # Clean typographic title slide: NO placeholder circles
            rect(c, 1.0, 1.05, 1.4, 0.07, fill=t.accent)
            if kicker:
                fit_text(c, 1.0, 1.30, 11.2, 0.40, kicker, 12, 10, t.accent, True, upper=True)
            _editorial_title_with_pill(c, 1.0, 1.80, 11.2, 2.95, title, t.title, max(t.comp.title_max, 52), 34)
            rect(c, 1.0, 4.95, 1.4, 0.06, fill=t.accent2)
            if tag:
                fit_text(c, 1.0, 5.25, 10.6, 1.35, tag, 22, 18, t.muted)
        return

    if t.id == "bold_dark_tech":
        tw = 7.1 if img else 10.8
        if kicker:
            fit_text(c, 0.9, 1.05, tw, 0.38, kicker, 12, 10, t.accent, True, upper=True)
        fit_text(c, 0.9, 1.55, tw, 2.85, title, max(t.comp.title_max, 50), 36, t.title, True, font=t.font_title, valign="m", role="slide_title")
        rect(c, 0.9, 4.62, 0.85, 0.08, fill=t.accent)
        rect(c, 1.80, 4.62, 0.55, 0.08, fill=t.accent2)
        if tag:
            fit_text(c, 0.9, 4.92, tw, 1.50, tag, 22, 16, t.muted)
        if img:
            _add_image(c, img, 8.45, 0.75, 4.10, H - 1.5, framed=True)
        return

    if t.id == "vibrant_retro_modern":
        if img:
            split_x = 6.15
            rect(c, 0, 0, split_x, H, fill=t.accent)
            if kicker:
                fit_text(c, 0.85, 1.15, split_x - 1.5, 0.40, kicker, 12, 10, t.accent2, True, upper=False)
            fit_text(c, 0.85, 1.65, split_x - 1.4, 3.05, title, max(t.comp.title_max, 50), 34, t.on_accent, True, font=t.font_title, valign="m", role="slide_title")
            rect(c, 0.85, 4.85, 1.1, 0.07, fill=t.accent2)
            if tag:
                fit_text(c, 0.85, 5.15, split_x - 1.4, 1.45, tag, 20, 16, t.on_accent)
            _add_image(c, img, split_x + 0.55, 0.80, W - split_x - 1.10, H - 1.60, framed=True)
        else:
            # Full-width editorial coral hero with purely decorative corner block (no text placeholder card)
            rect(c, 0, 0, W, H, fill=t.accent)
            rect(c, W - 2.2, 0, 2.2, 0.34, fill=t.accent2)
            rect(c, W - 0.34, 0, 0.34, 1.85, fill=t.accent2)
            tw = W - 2.3
            if kicker:
                fit_text(c, 0.95, 1.15, tw, 0.40, kicker, 12, 10, t.accent2, True, upper=False)
            fit_text(c, 0.95, 1.65, tw, 2.95, title, max(t.comp.title_max, 54), 34, t.on_accent, True, font=t.font_title, valign="m", role="slide_title")
            rect(c, 0.95, 4.78, 1.4, 0.08, fill=t.accent2)
            if tag:
                fit_text(c, 0.95, 5.08, tw - 0.4, 1.35, tag, 22, 16, t.on_accent)
            if c.deck_title:
                text(c, 0.95, H - 0.55, 7.5, 0.30, c.deck_title, 12, t.on_accent)
            text(c, W - 2.55, H - 0.55, 1.6, 0.30, f"{c.total} slides", 12, t.on_accent, align="r")
        return

    light = None
    if img and t.comp.image_style == "overlay":
        _add_image(c, img, 0, 0, W, H, framed=False)
        rect(c, 0, 0, W, H, fill="0B0B0F", alpha=0.62)
        light = "FFFFFF"
    tcol, mcol = (light, "D8D8DE") if light else (t.title, t.muted)
    if place == "center" or light:
        if img and not light:
            _add_image(c, img, 0, 0, W, H, framed=False)
            rect(c, 0, 0, W, H, fill="0B0B0F", alpha=0.62)
            tcol, mcol, light = "FFFFFF", "D8D8DE", "FFFFFF"
        al = "c" if place == "center" else "l"
        x0, ww = (1.2, W - 2.4) if al == "c" else (0.9, 8.6)
        if kicker:
            fit_text(c, x0, 1.85, ww, 0.42, kicker, 12, 10, t.accent if not light else "FFFFFF", True, align=al, upper=True)
        used = fit_text(c, x0, 2.4, ww, 2.4, title, max(t.comp.title_max, 54), 40, tcol, True, align=al, font=t.font_title, valign="m", role="slide_title")
        rect(c, x0 if al == "l" else (W - 1.4) / 2, 4.95, 1.4, 0.08, fill=t.accent)
        if tag:
            fit_text(c, x0, 5.2, ww, 1.2, tag, 24, 18, mcol, align=al)
        return
    if place == "rail":
        rect(c, 0, 0, 0.2, H, fill=t.accent)
        if kicker:
            fit_text(c, 1.0, 1.4, 6.8, 0.4, kicker, 12, 10, t.accent, True, upper=True)
        fit_text(c, 1.0, 1.9, 6.8, 3.0, title, max(t.comp.title_max, 50), 40, tcol, True, font=t.font_title, valign="m", role="slide_title")
        if tag:
            fit_text(c, 1.0, 5.1, 6.4, 1.4, tag, 22, 18, mcol)
        _hero_panel(c, img, (8.3, 0.0, W - 8.3, H))
        return
    if place == "band":
        pw = 4.4
        rect(c, 0, 0, pw, H, fill=t.accent)
        if kicker:
            fit_text(c, 0.6, 0.7, pw - 1.0, 0.6, kicker, 12, 10, t.on_accent, True, upper=True)
        text(c, 0.6, H - 1.3, pw - 1, 0.6, f"{c.total} slides", 14, t.on_accent)
        tw = W - pw - (5.2 if img else 1.6)
        fit_text(c, pw + 0.8, 1.6, tw, 3.0, title, max(t.comp.title_max, 48), 28, tcol, True, font=t.font_title, valign="m", role="slide_title")
        if tag:
            fit_text(c, pw + 0.8, 4.9, tw, 1.5, tag, 22, 18, mcol)
        if img:
            _hero_panel(c, img, (W - 4.0, 0.9, 3.2, H - 1.8), framed=True)
        return
    # top: big title, framed hero at right
    if kicker:
        fit_text(c, 0.9, 0.85, 7.0, 0.38, kicker, 12, 10, t.accent, True, upper=True)
    fit_text(c, 0.9, 1.3, 6.3, 3.0, title, max(t.comp.title_max, 50), 36, tcol, True, font=t.font_title, valign="m", role="slide_title")
    rect(c, 0.9, 4.5, 1.2, 0.08, fill=t.accent)
    if tag:
        fit_text(c, 0.9, 4.85, 6.2, 1.6, tag, 22, 18, mcol)
    _hero_panel(c, img, (7.75, 0.75, W - 7.75 - 0.75, H - 1.5), framed=True)


def _hero_panel(c, img, r, framed=False):
    x, y, w, h = r
    t = c.t
    if img:
        _add_image(c, img, x, y, w, h, framed=framed)
        return
    if t.id == "editorial_luxury":
        return
    # No relevant photo: a purely geometric composition from the theme's own colours (not a fake image)
    rect(c, x, y, w, h, fill=t.accent, radius=t.radius if framed else 0)
    d = min(w, h)
    ellipse(c, x + w - d * 0.86, y + h * 0.1, d * 0.8, d * 0.8, fill=t.accent2, alpha=0.55)
    ellipse(c, x + d * 0.06, y + h - d * 0.56, d * 0.5, d * 0.5, fill=t.bg, alpha=0.25)
    rect(c, x + w * 0.1, y + h * 0.86, w * 0.5, 0.07, fill=t.on_accent)


def _section_slide(c, spec, img=None):
    t = c.t
    raw_kicker = str(spec.get("kicker") or "").strip()
    is_short_num = bool(raw_kicker) and (len(raw_kicker) <= 3 or raw_kicker.isdigit())
    num = raw_kicker if is_short_num else f"{c.idx + 1:02d}"
    small_kicker = "" if is_short_num else raw_kicker
    tw = W - (6.0 if img else 3.0)

    if t.id == "editorial_luxury":
        rect(c, 0, 0, W, H, fill=t.bg)
        fit_text(c, 0.95, 1.05, tw, 1.95, num, 118, 48, t.accent, True, font=t.font_title)
        line(c, 0.95, 3.12, 0.95 + min(tw, 4.2), 3.12, t.accent, lw=1.25)
        if small_kicker:
            fit_text(c, 0.95, 3.30, tw, 0.36, small_kicker, 12, 10, t.accent, True, upper=True)
        title_y = 3.80 if small_kicker else 3.45
        used = fit_text(c, 0.95, title_y, tw, 1.75, spec["title"], 48, 32, t.title, True, font=t.font_title, role="slide_title")
        if spec.get("tagline"):
            tag_y = max(5.70, title_y + used + 0.22)
            if H - 0.5 - tag_y > 0.35:
                fit_text(c, 0.95, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, t.muted)
        if img:
            _hero_panel(c, img, (W - 4.3, 0.9, 3.4, H - 1.8), framed=True)
        return

    if t.id == "bold_dark_tech":
        rect(c, 0, 0, W, H, fill=t.bg)
        _ornament(c, "dots", 0.9, 0.4)
        fit_text(c, 0.9, 1.15 if small_kicker else 1.45, tw, 2.0, num, 120, 48, t.accent, True, font=t.font_title)
        if small_kicker:
            fit_text(c, 0.9, 3.30, tw, 0.38, small_kicker, 12, 10, t.accent2, True, upper=True)
        title_y = 3.82
        used = fit_text(c, 0.9, title_y, tw, 1.75, spec["title"], 48, 32, t.title, True, font=t.font_title, role="slide_title")
        if spec.get("tagline"):
            tag_y = max(5.75, title_y + used + 0.20)
            if H - 0.5 - tag_y > 0.35:
                fit_text(c, 0.9, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, t.muted)
        if img:
            _hero_panel(c, img, (W - 4.3, 0.9, 3.4, H - 1.8), framed=True)
        return

    if t.id == "vibrant_retro_modern":
        rect(c, 0, 0, W, H, fill=t.accent)
        # Corner-block ornament matching content slides, in contrasting accent2
        rect(c, W - 1.6, 0, 1.6, 0.22, fill=t.accent2)
        rect(c, W - 0.22, 0, 0.22, 1.2, fill=t.accent2)
        fit_text(c, 0.9, 1.15 if small_kicker else 1.45, tw, 2.0, num, 120, 48, t.accent2, True, font=t.font_title)
        if small_kicker:
            fit_text(c, 0.9, 3.30, tw, 0.38, small_kicker, 12, 10, t.accent2, True, upper=True)
        title_y = 3.82
        used = fit_text(c, 0.9, title_y, tw, 1.75, spec["title"], 48, 32, t.on_accent, True, font=t.font_title, role="slide_title")
        if spec.get("tagline"):
            tag_y = max(5.75, title_y + used + 0.20)
            if H - 0.5 - tag_y > 0.35:
                fit_text(c, 0.9, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, t.on_accent)
        if img:
            _hero_panel(c, img, (W - 4.3, 0.9, 3.4, H - 1.8), framed=True)
        return

    if t.id in ("organic_botanical", "kyoto_matcha", "espresso_chrome"):
        rect(c, 0, 0, W, H, fill=t.bg)
        if t.id == "kyoto_matcha":
            rect(c, 0, 0, 0.42, H, fill=t.card)
            line(c, 0.42, 0.6, 0.42, H - 0.6, t.accent, lw=1.0)
        elif t.id == "espresso_chrome":
            line(c, 0.95, 0.65, W - 0.95, 0.65, t.accent2, lw=0.8)
            line(c, 0.95, H - 0.65, W - 0.95, H - 0.65, t.accent2, lw=0.8)
        else:
            # organic_botanical soft corner arc accent
            ellipse(c, W - 2.6, -1.0, 3.4, 3.4, fill=t.card)
        fit_text(c, 0.95, 1.05, tw, 1.95, num, 118, 48, t.accent, True, font=t.font_title)
        line(c, 0.95, 3.12, 0.95 + min(tw, 4.2), 3.12, t.accent, lw=1.25)
        if small_kicker:
            fit_text(c, 0.95, 3.30, tw, 0.36, small_kicker, 12, 10, t.accent, True, upper=True)
        title_y = 3.80 if small_kicker else 3.45
        used = fit_text(c, 0.95, title_y, tw, 1.75, spec["title"], 48, 32, t.title, True, font=t.font_title, role="slide_title")
        if spec.get("tagline"):
            tag_y = max(5.70, title_y + used + 0.22)
            if H - 0.5 - tag_y > 0.35:
                fit_text(c, 0.95, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, t.muted)
        if img:
            _hero_panel(c, img, (W - 4.3, 0.9, 3.4, H - 1.8), framed=True)
        return

    if t.id == "broadsheet_press":
        rect(c, 0, 0, W, H, fill=t.bg)
        line(c, 0.95, 0.72, W - 0.95, 0.72, t.title, lw=2.0)
        line(c, 0.95, 0.80, W - 0.95, 0.80, t.title, lw=0.75)
        fit_text(c, 0.95, 1.10, tw, 1.90, num, 116, 48, t.accent, True, font=t.font_title)
        if small_kicker:
            fit_text(c, 0.95, 3.15, tw, 0.36, small_kicker, 12, 10, t.accent, True, upper=True)
        title_y = 3.65 if small_kicker else 3.35
        used = fit_text(c, 0.95, title_y, tw, 1.80, spec["title"], 48, 32, t.title, True, font=t.font_title, role="slide_title")
        line(c, 0.95, min(H - 0.85, title_y + used + 0.25), W - 0.95, min(H - 0.85, title_y + used + 0.25), t.border, lw=1.0)
        if spec.get("tagline"):
            tag_y = max(5.75, title_y + used + 0.38)
            if H - 0.5 - tag_y > 0.35:
                fit_text(c, 0.95, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, t.muted)
        if img:
            _hero_panel(c, img, (W - 4.3, 1.05, 3.4, H - 2.0), framed=True)
        return

    if t.id in ("pastel_bento", "aurora_saas", "cloud_lilac"):
        rect(c, 0, 0, W, H, fill=t.card if t.id == "pastel_bento" else t.bg)
        if t.id in ("aurora_saas", "cloud_lilac"):
            _ornament(c, "dots", 0.9, 0.4)
        else:
            rect(c, W - 1.5, 0.35, 1.0, 0.22, fill=t.accent2, radius=0.11)
        fit_text(c, 0.95, 1.10, tw, 1.95, num, 118, 48, t.accent, True, font=t.font_title)
        rect(c, 0.95, 3.12, 1.4, 0.10, fill=t.accent2, radius=0.05)
        if small_kicker:
            fit_text(c, 0.95, 3.35, tw, 0.36, small_kicker, 12, 10, t.accent, True, upper=True)
        title_y = 3.82 if small_kicker else 3.48
        used = fit_text(c, 0.95, title_y, tw, 1.75, spec["title"], 48, 32, t.title, True, font=t.font_title, role="slide_title")
        if spec.get("tagline"):
            tag_y = max(5.72, title_y + used + 0.22)
            if H - 0.5 - tag_y > 0.35:
                fit_text(c, 0.95, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, t.muted)
        if img:
            _hero_panel(c, img, (W - 4.3, 0.9, 3.4, H - 1.8), framed=True)
        return

    rect(c, 0, 0, W, H, fill=t.accent if not t.dark else t.card)
    col = t.on_accent if not t.dark else t.title
    kcol = t.accent if t.dark and t.accent != t.card else col
    fit_text(c, 0.9, 1.15 if small_kicker else 1.5, tw, 2.05, num, 120, 48, col, True, font=t.font_title)
    if small_kicker:
        fit_text(c, 0.9, 3.35, tw, 0.38, small_kicker, 12, 10, kcol, True, upper=True)
    title_y = 3.85
    used = fit_text(c, 0.9, title_y, tw, 1.75, spec["title"], 48, 32, col, True, font=t.font_title, role="slide_title")
    if spec.get("tagline"):
        tag_y = max(5.75, title_y + used + 0.20)
        if H - 0.5 - tag_y > 0.35:
            fit_text(c, 0.9, tag_y, tw, H - 0.5 - tag_y, spec["tagline"], 22, 16, col)
    if img:
        _hero_panel(c, img, (W - 4.3, 0.9, 3.4, H - 1.8), framed=True)


def _is_photo_statement(spec, img) -> bool:
    blocks = normalize_blocks(spec.get("blocks"))
    return bool(img) and not _is_masked_img(img) and len(blocks) == 1 and blocks[0]["type"] in SMALL


def _photo_statement(c, spec, img, block):
    """A full-slide photo with one sentence on it. The photo is darkened, so white text reads on any picture."""
    t = c.t
    c.gid = 0
    _add_image(c, img, 0, 0, W, H)
    rect(c, 0, 0, W, H, fill="0B0B0F", alpha=0.56)
    tw = 10.6
    if spec.get("kicker"):
        fit_text(c, 0.9, 3.05, tw, 0.35, spec["kicker"], 13, 11, "FFFFFF", True, upper=t.comp.uppercase_kicker)
    rect(c, 0.9, 3.48, 1.2, 0.07, fill=t.accent)
    used = fit_text(c, 0.9, 3.7, tw, 1.7, spec.get("title", ""), 46, 28, "FFFFFF", True, font=t.font_title, role="slide_title")
    c.gid = 1
    top = 3.7 + used + 0.18
    by = block.get("by") or ""
    fit_text(c, 0.9, top, tw, max(6.75 - top - (0.35 if by else 0), 0.5), block["text"], 24, 16, "F2F2F5", italic=block["type"] == "quote")
    if by:
        text(c, 0.9, 6.45, tw, 0.32, "— " + by, 14, "D8D8DE")
    c.gid = 0
    fit_text(c, 0.75, H - 0.5, 10.2, 0.3, c.source_note or c.deck_title, 12, 10, "D8D8DE")
    text(c, W - 1.75, H - 0.5, 1.0, 0.3, f"{c.idx + 1} / {c.total}", 12, "D8D8DE", align="r")


def _logo(c, kind, img):
    """The template's logo: bottom left on the cover, top right on content slides. Not on a photo, and not on section
    slides, whose brand-coloured background would swallow it."""
    if kind == "section" or kind != "title" and any(p["k"] == "image" and p["y"] < 0.95 and p["x"] + p["w"] > W - 2.4 for p in c.items):
        return
    max_w, max_h = (2.4, 0.6) if kind == "title" else (1.6, 0.48)
    aspect = float(c.t.logo.get("aspect") or 1)
    w = min(max_w, max_h * aspect)
    h = w / aspect
    x, y = (0.9, 6.55) if kind == "title" else (W - 0.75 - w, 0.42)
    c.gid = 0
    c.add({"k": "image", "x": x, "y": y, "w": w, "h": h, "src": {"url": c.t.logo["url"]}, "alt": "Logo", "r": 0, "line": None, "fy": 0.5, "fit": "contain"})


def build_scene(spec: dict, theme_name, idx=0, total=1, deck_title="") -> dict:
    """spec: {title, tagline?, kicker?, kind: title|section|content, blocks[], image?}"""
    t = resolve_theme(theme_name)
    c = Ctx(t=t, idx=idx, total=total, deck_title=deck_title, source_note=str(spec.get("source_note") or ""))
    kind = spec.get("kind") or "content"
    img = spec.get("image")
    if kind == "title":
        _title_slide(c, spec, img)
    elif kind == "section":
        _section_slide(c, spec, img)
    elif _is_photo_statement(spec, img):
        _photo_statement(c, spec, img, normalize_blocks(spec.get("blocks"))[0])
    else:
        blocks = normalize_blocks(spec.get("blocks"))
        flip = t.comp.mirror and idx % 2 == 1
        has_wide = any(b["type"] in WIDE for b in blocks)
        iw = min(3.2, (W - 1.5) * 0.30) if has_wide else min(4.6, (W - 1.5) * 0.38)
        img_style = "framed" if (t.comp.title_place == "rail" and t.comp.image_style == "bleed") else t.comp.image_style
        has_bleed_img = bool(img and blocks and img_style == "bleed")
        side_bleed = (iw, flip) if has_bleed_img else None
        area = _frame(c, spec.get("title", ""), spec.get("tagline", ""), spec.get("kicker", ""), side_bleed=side_bleed,
                      rail_img=bool(img and blocks))
        x, y, w, h = area
        if img and blocks and c.rail_slot:
            c.gid = 90
            r_image(c, {"src": img, "caption": ""}, c.rail_slot, style="framed")
        elif img and not blocks:
            c.gid = 90
            r_image(c, {"src": img, "caption": ""}, (x, y, w, h), style="framed")
        elif img and blocks:
            if has_wide and w < 8.5:
                ih = min(2.0, h * 0.34)
                c.gid = 90
                r_image(c, {"src": img, "caption": ""}, (x, y + h - ih, w, ih), style="framed")
                h -= ih + 0.3
            elif img_style == "bleed":
                iw = min(3.2, w * 0.30) if has_wide else min(4.6, w * 0.38)
                ix = (W - iw) if not flip else 0
                c.gid = 90
                iy = 1.65 if t.comp.title_place == "band" else 0
                ih = H - iy
                r_image(c, {"src": img, "caption": ""}, (ix, iy, iw, ih), style="bleed")
                if not flip:
                    w = W - iw - 0.75 - 0.4
                    x = 0.75
                else:
                    x = iw + 0.5
                    w = W - iw - 0.75 - 0.5
                if t.comp.title_place == "rail":
                    w = max(w, 4.0)
            else:
                iw = min(3.2, w * 0.30) if has_wide else min(4.6, w * 0.38)
                c.gid = 90
                ix = x + w - iw if not flip else x
                r_image(c, {"src": img, "caption": ""}, (ix, y, iw, h), style="framed")
                if not flip:
                    w -= iw + 0.4
                else:
                    x += iw + 0.4
                    w -= iw + 0.4
        gap = 0.35 * t.comp.gap
        for i, (b, rr) in enumerate(_place(blocks, (x, y, w, h), gap, flip, t.font_title)):
            c.gid = i + 1
            RENDER[b["type"]](c, b, rr)
    if t.logo:
        _logo(c, kind, img)
    return {"w": W, "h": H, "bg": t.bg, "items": c.items, "transition": t.comp.transition, "entrance": t.comp.entrance,
            "warnings": c.warnings, "theme": t.id, "title": spec.get("title", ""),
            "tokens": {"bg": t.bg, "card": t.card, "title": t.title, "body": t.body, "muted": t.muted, "accent": t.accent, "accent2": t.accent2,
                       "border": t.border, "font_title": t.font_title, "font_body": t.font_body}, "notes": spec.get("notes", ""), "kind": kind}
