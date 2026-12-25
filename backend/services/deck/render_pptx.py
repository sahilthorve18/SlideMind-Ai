"""Scene -> native, editable PowerPoint. Charts are real PowerPoint charts, diagrams are real shapes,
each block is grouped and animated (fade/wipe entrance), and slides carry a transition."""
import io
import logging

from lxml import etree
from pptx import Presentation as Pptx
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE, MSO_THEME_COLOR
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE, PP_PLACEHOLDER
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.package import Part
from pptx.opc.packuri import PackURI
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from . import fonts, icons, images

log = logging.getLogger(__name__)
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
ALIGN = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}
VALIGN = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}


def _rgb(h):
    return RGBColor.from_string(h.upper())


class _Theme:
    """The deck's colours and fonts as PowerPoint theme entries. Shapes refer to them, so changing the theme colours or
    fonts in PowerPoint restyles the whole deck."""

    def __init__(self, tokens: dict | None):
        t = tokens or {}
        self.t = t
        self.colors, self.xml = {}, {}
        order = (("lt1", "bg", "BACKGROUND_1"), ("dk1", "title", "TEXT_1"), ("dk2", "body", "TEXT_2"), ("lt2", "card", "BACKGROUND_2"),
                 ("accent1", "accent", "ACCENT_1"), ("accent2", "accent2", "ACCENT_2"), ("accent3", "muted", "ACCENT_3"),
                 ("accent4", "border", "ACCENT_4"))
        for slot, key, member in order:
            if t.get(key):
                self.xml[slot] = t[key].upper()
                self.colors.setdefault(t[key].upper(), getattr(MSO_THEME_COLOR, member))
        self.used: set[tuple[str, bool, bool]] = set()

    def color(self, fmt, h: str) -> None:
        hit = self.colors.get(h.upper())
        if hit is None:
            fmt.rgb = _rgb(h)
        else:
            fmt.theme_color = hit

    def font(self, run, p: dict) -> None:
        family, bold, italic = p.get("font") or fonts.SANS, bool(p.get("bold")), bool(p.get("italic"))
        name = "+mj-lt" if family == self.t.get("font_title") else "+mn-lt" if family == self.t.get("font_body") else family
        run.font.name = name
        self.used.add((family, bold, italic))
        script = fonts.script_in(p["text"])
        if script:
            indic = f"Noto Sans {script}"
            self.used.add((indic, bold, False))
            rPr = run._r.get_or_add_rPr()
            rPr.set("lang", fonts.LANG_TAGS[script])
            for tag in ("a:ea", "a:cs"):
                el = etree.SubElement(rPr, qn(tag))
                el.set("typeface", indic)


def _apply_theme(prs, th: _Theme) -> None:
    """Write colours and fonts into the slide master, stretch its placeholders to the page and give it the deck's background."""
    if not th.t:
        return
    master = prs.slide_master
    part = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
    root = etree.fromstring(part.blob)
    scheme = root.find(".//" + qn("a:clrScheme"))
    scheme.set("name", "SlideMind")
    for slot, value in th.xml.items():
        el = scheme.find(qn("a:" + slot))
        for child in list(el):
            el.remove(child)
        etree.SubElement(el, qn("a:srgbClr")).set("val", value)
    fs = root.find(".//" + qn("a:fontScheme"))
    fs.set("name", "SlideMind")
    for tag, key in (("a:majorFont", "font_title"), ("a:minorFont", "font_body")):
        fs.find(qn(tag)).find(qn("a:latin")).set("typeface", th.t[key])
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    across, down = prs.slide_width / Inches(10), prs.slide_height / Inches(7.5)
    for owner in (master, *master.slide_layouts):
        for sh in owner.shapes:
            xfrm = sh._element.find(".//" + qn("a:xfrm"))
            if xfrm is not None:
                for tag, attr, scale in (("a:off", "x", across), ("a:ext", "cx", across), ("a:off", "y", down), ("a:ext", "cy", down)):
                    el = xfrm.find(qn(tag))
                    el.set(attr, str(int(int(el.get(attr)) * scale)))
    master.background.fill.solid()
    master.background.fill.fore_color.theme_color = MSO_THEME_COLOR.BACKGROUND_1


def _embed_fonts(prs, th: _Theme) -> None:
    """Put the fonts used in the deck inside the file, so it looks the same on a computer that does not have them."""
    families: dict[str, set] = {}
    for family, bold, italic in th.used:
        if fonts.bundled(family):
            families.setdefault(family, {(False, False)}).add((bold, italic))
    if not families:
        return
    root = prs.part._element
    lst = etree.Element(qn("p:embeddedFontLst"))
    n = 0
    for family in sorted(families):
        entry = etree.SubElement(lst, qn("p:embeddedFont"))
        etree.SubElement(entry, qn("p:font")).set("typeface", family)
        for tag, style in (("regular", (False, False)), ("bold", (True, False)), ("italic", (False, True)), ("boldItalic", (True, True))):
            path = fonts.file_for(family, *style) if style in families[family] else None
            if path is None:
                continue
            n += 1
            part = Part(PackURI(f"/ppt/fonts/font{n}.fntdata"), "application/x-fontdata", prs.part.package, fonts.eot(path))
            rid = prs.part.relate_to(part, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font")
            etree.SubElement(entry, qn("p:" + tag)).set(qn("r:id"), rid)
    root.set("embedTrueTypeFonts", "1")
    root.set("saveSubsetFonts", "1")
    root.find(qn("p:notesSz")).addnext(lst)


def _no_effects(sp):
    st = sp._element.find(qn("p:style"))
    if st is not None:  # drop theme style refs: no inherited shadows/outlines, only what we set explicitly
        sp._element.remove(st)
    spPr = sp._element.spPr
    if spPr.find(qn("a:effectLst")) is None:
        etree.SubElement(spPr, qn("a:effectLst"))


def _set_alpha(shape, alpha):
    if alpha is None or alpha >= 1:
        return
    clr = shape._element.spPr.find(qn("a:solidFill"))
    if clr is not None:
        for c in clr:
            a = etree.SubElement(c, qn("a:alpha"))
            a.set("val", str(int(alpha * 100000)))


def _style(shape, p, th):
    if p.get("fill"):
        shape.fill.solid()
        th.color(shape.fill.fore_color, p["fill"])
        _set_alpha(shape, p.get("alpha"))
    else:
        shape.fill.background()
    if p.get("line"):
        th.color(shape.line.color, p["line"])
        shape.line.width = Pt(p.get("lw", 1))
    else:
        shape.line.fill.background()
    _no_effects(shape)


def _draw(shapes, p, ids, th, owner_user_id: str | None = None, holder=None):
    k = p["k"]
    if k in ("rect", "ellipse"):
        r = p.get("r", 0) if k == "rect" else 0
        kind = MSO_SHAPE.OVAL if k == "ellipse" else (MSO_SHAPE.ROUNDED_RECTANGLE if r > 0.001 else MSO_SHAPE.RECTANGLE)
        sh = shapes.add_shape(kind, Inches(p["x"]), Inches(p["y"]), Inches(p["w"]), Inches(p["h"]))
        if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
            sh.adjustments[0] = min(0.5, r / max(min(p["w"], p["h"]), 0.01))
        _style(sh, p, th)
        sh.text_frame.text = ""
        ids.append(sh.shape_id)
    elif k == "line":
        ln = shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(p["x1"]), Inches(p["y1"]), Inches(p["x2"]), Inches(p["y2"]))
        th.color(ln.line.color, p["color"])
        ln.line.width = Pt(p.get("lw", 1.5))
        if p.get("dash"):
            ln.line.dash_style = MSO_LINE.DASH
        if p.get("arrow"):
            lnel = ln.line._get_or_add_ln()
            te = etree.SubElement(lnel, qn("a:tailEnd"))
            te.set("type", "triangle")
            te.set("w", "med")
            te.set("len", "med")
        st = ln._element.find(qn("p:style"))
        if st is not None:
            ln._element.remove(st)
        ids.append(ln.shape_id)
    elif k == "text":
        if holder is not None:  # the slide's real title: outline view, navigation and screen readers use it
            tb = holder
            tb.left, tb.top, tb.width, tb.height = Inches(p["x"]), Inches(p["y"]), Inches(p["w"]), Inches(p["h"])
        else:
            tb = shapes.add_textbox(Inches(p["x"]), Inches(p["y"]), Inches(p["w"]), Inches(p["h"]))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = VALIGN.get(p.get("valign", "t"), MSO_ANCHOR.TOP)
        from pptx.enum.text import MSO_AUTO_SIZE
        tf.auto_size = MSO_AUTO_SIZE.NONE
        para = tf.paragraphs[0]
        para.alignment = ALIGN.get(p.get("align", "l"), PP_ALIGN.LEFT)
        run = para.add_run()
        run.text = p["text"]
        f = run.font
        f.size = Pt(p["size"])
        f.bold = bool(p.get("bold"))
        f.italic = bool(p.get("italic"))
        para.line_spacing = 1.0
        th.color(f.color, p["color"])
        th.font(run, p)
        ids.append(tb.shape_id)
    elif k == "icon":
        sh = shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(p["x"]), Inches(p["y"]), Inches(p["w"]), Inches(p["h"]))
        sh.name = f"Icon: {p.get('name', '')}"
        _style(sh, {"line": p["color"], "lw": p["lw"]}, th)
        spPr = sh._element.spPr
        geom = etree.Element(qn("a:custGeom"))
        for tag in ("a:avLst", "a:gdLst", "a:ahLst", "a:cxnLst"):
            etree.SubElement(geom, qn(tag))
        etree.SubElement(geom, qn("a:rect")).attrib.update({"l": "0", "t": "0", "r": "r", "b": "b"})
        path = etree.SubElement(etree.SubElement(geom, qn("a:pathLst")), qn("a:path"))
        path.attrib.update({"w": "2400", "h": "2400", "fill": "none"})
        for cmd in icons.commands(p["d"]):
            el = etree.SubElement(path, qn({"M": "a:moveTo", "L": "a:lnTo", "C": "a:cubicBezTo", "Z": "a:close"}[cmd[0]]))
            for i in range(1, len(cmd), 2):
                etree.SubElement(el, qn("a:pt")).attrib.update({"x": str(round(cmd[i] * 100)), "y": str(round(cmd[i + 1] * 100))})
        old = spPr.find(qn("a:prstGeom"))
        spPr.replace(old, geom)
        ln = sh.line._get_or_add_ln()
        ln.set("cap", "rnd")
        etree.SubElement(ln, qn("a:round"))
        ids.append(sh.shape_id)
    elif k == "image":
        raw = images.image_bytes(p.get("src"), owner_user_id=owner_user_id)
        conv = images.to_png_or_jpeg(raw, p.get("max_px")) if raw else None
        if not conv:
            return  # no fallback image: leave the area empty, the layout still stands
        data, iw, ih = conv
        x, y, w, h = p["x"], p["y"], p["w"], p["h"]
        if p.get("fit") == "contain":
            sc_ = min(w / max(iw, 1), h / max(ih, 1))
            dw, dh = iw * sc_, ih * sc_
            nx = x + (w - dw) / 2
            ny = y + (h - dh) / 2
            pic = shapes.add_picture(io.BytesIO(data), Inches(nx), Inches(ny), Inches(dw), Inches(dh))
        else:
            pic = shapes.add_picture(io.BytesIO(data), Inches(x), Inches(y), Inches(w), Inches(h))
            ar_box, ar_img = w / h, iw / ih
            if ar_img > ar_box:
                cut = (1 - ar_box / ar_img) / 2
                pic.crop_left = pic.crop_right = cut
            else:
                cut = 1 - ar_img / ar_box
                fy = float(p.get("fy", 0.5))  # share of the vertical overflow cut from the top
                pic.crop_top, pic.crop_bottom = cut * fy, cut * (1 - fy)
        if p.get("r", 0) > 0.001:
            pic.auto_shape_type = MSO_SHAPE.ROUNDED_RECTANGLE
            av = pic._element.spPr.find(qn("a:prstGeom")).find(qn("a:avLst"))
            if av is None:
                av = etree.SubElement(pic._element.spPr.find(qn("a:prstGeom")), qn("a:avLst"))
            gd = etree.SubElement(av, qn("a:gd"))
            gd.set("name", "adj")
            gd.set("fmla", f"val {int(min(0.5, p['r'] / min(w, h)) * 100000)}")
        if p.get("line"):
            th.color(pic.line.color, p["line"])
            pic.line.width = Pt(0.75)
        if p.get("alt"):
            pic._element.nvPicPr.cNvPr.set("descr", p["alt"])
        ids.append(pic.shape_id)


def _chart(slide, p, th):
    cd = CategoryChartData()
    cd.categories = p["labels"]
    for s in p["series"]:
        cd.add_series(s["name"] or "Series", s["values"])
    kind = {"bar": XL_CHART_TYPE.COLUMN_CLUSTERED, "hbar": XL_CHART_TYPE.BAR_CLUSTERED, "line": XL_CHART_TYPE.LINE_MARKERS,
            "pie": XL_CHART_TYPE.PIE, "donut": XL_CHART_TYPE.DOUGHNUT}[p["kind"]]
    gf = slide.shapes.add_chart(kind, Inches(p["x"]), Inches(p["y"]), Inches(p["w"]), Inches(p["h"]), cd)
    ch = gf.chart
    ch.font.size = Pt(p.get("size", 14))
    th.color(ch.font.color, p["fg"])
    ch.font.name = p.get("font") or fonts.SANS
    th.used.update({(p.get("font") or fonts.SANS, False, False), (p.get("font") or fonts.SANS, True, False)})
    ch.has_title = False
    multi = len(p["series"]) > 1
    pie = p["kind"] in ("pie", "donut")
    ch.has_legend = multi or pie
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM if not pie else XL_LEGEND_POSITION.RIGHT
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(14)
        th.color(ch.legend.font.color, p["fg"])
    plot = ch.plots[0]
    if pie:
        for i, pt in enumerate(p["series"][0]["values"]):
            point = plot.series[0].points[i]
            point.format.fill.solid()
            th.color(point.format.fill.fore_color, p["colors"][i % len(p["colors"])])
            th.color(point.format.line.color, p["bg"])
        plot.has_data_labels = True
        plot.data_labels.font.size = Pt(14)
        plot.data_labels.font.bold = True
        plot.data_labels.number_format = "General"
        plot.data_labels.number_format_is_linked = False
    else:
        for i, s in enumerate(plot.series):
            col = p["colors"][i % len(p["colors"])]
            if p["kind"] == "line":
                th.color(s.format.line.color, col)
                s.format.line.width = Pt(3)
                s.smooth = False
                s.marker.format.fill.solid()
                th.color(s.marker.format.fill.fore_color, col)
            else:
                s.format.fill.solid()
                th.color(s.format.fill.fore_color, col)
        if p["kind"] != "line":
            plot.gap_width = 70
        if not multi:
            plot.has_data_labels = True
            plot.data_labels.font.size = Pt(14)
            th.color(plot.data_labels.font.color, p["fg"])
            plot.data_labels.number_format = 'General' + ((' "' + p["unit"].replace('"', '') + '"') if p.get("unit") else "")
            plot.data_labels.number_format_is_linked = False
        va = ch.value_axis
        th.color(va.major_gridlines.format.line.color, p["grid"])
        va.format.line.fill.background()
        va.tick_labels.font.size = Pt(12)
        ch.category_axis.tick_labels.font.size = Pt(13)
        th.color(ch.category_axis.format.line.color, p["grid"])
    return gf.shape_id


def _fx(spid, cid, node, entrance, delay=0):
    if entrance == "wipe":
        pid, sub, filt = 22, 8, "wipe(left)"
    else:
        pid, sub, filt = 10, 0, "fade"
    return (
        f'<p:par><p:cTn id="{cid}" presetID="{pid}" presetClass="entr" presetSubtype="{sub}" fill="hold" nodeType="{node}">'
        f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>'
        f'<p:set><p:cBhvr><p:cTn id="{cid + 1}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl><p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
        f'<p:to><p:strVal val="visible"/></p:to></p:set>'
        f'<p:animEffect transition="in" filter="{filt}"><p:cBhvr><p:cTn id="{cid + 2}" dur="450"/>'
        f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:animEffect></p:childTnLst></p:cTn></p:par>'
    )


def _add_animation(slide, blocks_ids, entrance):
    """blocks_ids: list of lists of shape ids. Each block fades/wipes in after the previous one, automatically."""
    if not blocks_ids:
        return
    cid = [3]

    def nid(n=3):
        v = cid[0]
        cid[0] += n
        return v

    inner = ""
    t = 0
    for ids in blocks_ids:
        eid_cn = nid(1)
        effects = ""
        for j, sid in enumerate(ids):
            effects += _fx(sid, nid(3), "afterEffect" if j == 0 else "withEffect", entrance)
        inner += (f'<p:par><p:cTn id="{eid_cn}" fill="hold"><p:stCondLst><p:cond delay="{t}"/></p:stCondLst>'
                  f'<p:childTnLst>{effects}</p:childTnLst></p:cTn></p:par>')
        t += 650
    xml = (
        f'<p:timing xmlns:p="{NS_P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
        f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'
        f'<p:par><p:cTn id="{nid(1)}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>'
        f'<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>{inner}</p:childTnLst></p:cTn></p:par>'
        f'</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
        f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
        f'</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>')
    slide._element.append(etree.fromstring(xml))


def _transition(slide, kind):
    inner = {"fade": "<p:fade/>", "push": '<p:push dir="l"/>', "wipe": '<p:wipe dir="l"/>'}.get(kind)
    if not inner:
        return
    xml = f'<p:transition xmlns:p="{NS_P}" spd="med">{inner}</p:transition>'
    slide._element.append(etree.fromstring(xml))


def scenes_to_pptx(scenes: list[dict], title: str, animations: bool = True, owner_user_id: str | None = None) -> bytes:
    prs = Pptx()
    page_h = scenes[0].get("h", 7.5) if scenes else 7.5
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(page_h)
    prs.core_properties.title = title[:200]
    th = _Theme(scenes[0].get("tokens") if scenes else None)
    _apply_theme(prs, th)
    title_only = prs.slide_layouts[5]
    for sc in scenes:
        s = prs.slides.add_slide(title_only)
        for ph in [ph for ph in s.placeholders if ph.placeholder_format.type != PP_PLACEHOLDER.TITLE]:
            ph._element.getparent().remove(ph._element)
        items_all, bg = list(sc["items"]), sc["bg"]
        first = items_all[0] if items_all else {}
        if first.get("k") == "rect" and first.get("alpha", 1) >= 1 and first["w"] >= 13.3 and first["h"] >= page_h - 0.01 and first.get("fill"):
            bg = first["fill"]  # a full-slide rectangle becomes the background, so it is never in the way of a click
            items_all.pop(0)
        if bg != th.t.get("bg"):
            s.background.fill.solid()
            th.color(s.background.fill.fore_color, bg)
        holder = s.shapes.title
        lead = next((p for p in items_all if p["k"] == "text" and p.get("role") == "title"), None)
        if lead is None:
            # the visible title is drawn in several pieces: keep the plain title just above the slide for navigation
            holder.left, holder.top, holder.width, holder.height = Inches(0.75), Inches(-0.9), Inches(11.8), Inches(0.6)
            holder.text_frame.text = str(sc.get("title") or title)[:200]
            holder.text_frame.paragraphs[0].runs[0].font.size = Pt(18)
        groups: dict[int, list] = {}
        for p in items_all:
            groups.setdefault(p.get("g", 0), []).append(p)
        anim_blocks = []
        for g in sorted(groups):
            items = groups[g]
            animated = 1 <= g < 90
            ids = []
            charts = [p for p in items if p["k"] == "chart"]
            drawn = [p for p in items if p["k"] != "chart"]
            if animated and len(drawn) > 1:
                grp = s.shapes.add_group_shape()
                for p in drawn:
                    _draw(grp.shapes, p, [], th, owner_user_id=owner_user_id)
                ids.append(grp.shape_id)
            else:
                for p in drawn:
                    if p is lead:  # drawn in order, so it stays above the band or photo behind it
                        s.shapes._spTree.append(holder._element)
                    _draw(s.shapes, p, ids, th, owner_user_id=owner_user_id, holder=holder if p is lead else None)
            for p in charts:
                ids.append(_chart(s, p, th))
            if animated and ids:
                anim_blocks.append(ids)
        if sc.get("notes"):
            s.notes_slide.notes_text_frame.text = sc["notes"]
        _transition(s, sc.get("transition"))
        if animations:
            _add_animation(s, anim_blocks, sc.get("entrance", "fade"))
    _embed_fonts(prs, th)
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()
