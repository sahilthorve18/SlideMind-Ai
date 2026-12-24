"""Turns the user's own .pptx template into a deck style: its colours, fonts and logo."""
import io
import zipfile

from lxml import etree

from . import fonts
from .measure import contrast
from .tokens import BRAND_PREFIX, _mix, pick_font

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
MAX_BYTES, MAX_UNPACKED = 25 * 1024 * 1024, 200 * 1024 * 1024
_XML = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


class TemplateError(ValueError):
    """The message is safe to show to the user."""


def _colour(node, scheme: dict, clr_map: dict) -> str | None:
    """Hex of the first plain colour inside a fill node."""
    if node is None:
        return None
    for el in node.iter(A + "srgbClr", A + "sysClr", A + "schemeClr"):
        if el.tag == A + "srgbClr":
            return el.get("val", "").upper() or None
        if el.tag == A + "sysClr":
            return (el.get("lastClr") or "").upper() or None
        name = el.get("val")
        base = scheme.get(clr_map.get(name, name))
        mod, off = el.find(A + "lumMod"), el.find(A + "lumOff")
        if base and mod is not None:  # "darker 25%" / "lighter 40%" variants of a theme colour
            m, o = int(mod.get("val")) / 100000, int(off.get("val")) / 100000 if off is not None else 0
            base = _mix(_mix("000000", base, m), "FFFFFF", o)
        return base
    return None


def _logo(prs) -> tuple[bytes, float] | None:
    """The small picture that repeats on the master or its layouts, else on the first slide."""
    area = prs.slide_width * prs.slide_height
    master = prs.slide_masters[0]
    best = None
    for rank, shapes in enumerate([master.shapes, *(lay.shapes for lay in master.slide_layouts), *(s.shapes for s in list(prs.slides)[:1])]):
        for sh in shapes:
            try:
                if sh.shape_type != 13:  # PICTURE
                    continue
                image = sh.image
                if image.content_type not in ("image/png", "image/jpeg") or len(image.blob) > 5 * 1024 * 1024:
                    continue
                size = sh.width * sh.height / area
                named = "logo" in f"{sh.name} {sh._element.nvPicPr.cNvPr.get('descr') or ''}".lower()
            except (AttributeError, KeyError, ValueError):
                continue
            if not 0 < size < 0.12 or not sh.height:
                continue
            key = (not named, rank)
            if best is None or key < best[0]:
                best = (key, image.blob, sh.width / sh.height)
    return (best[1], round(best[2], 3)) if best else None


def read_template(data: bytes) -> dict:
    """{"tokens": {...}, "fonts": {"title": {wanted, used}, "body": {...}}, "logo": (bytes, aspect) | None}"""
    from pptx import Presentation as Pptx
    if len(data) > MAX_BYTES:
        raise TemplateError("The template is larger than 25 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
                raise TemplateError("The template is too large when unpacked.")
        prs = Pptx(io.BytesIO(data))
        master = prs.slide_masters[0]
        theme_part = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
        theme = etree.fromstring(theme_part.blob, _XML)
    except TemplateError:
        raise
    except Exception as e:  # noqa: BLE001 - any broken file is the same message
        raise TemplateError("This file could not be read as a PowerPoint template (.pptx).") from e

    scheme = {el.tag.replace(A, ""): _colour(el, {}, {}) for el in theme.find(f".//{A}clrScheme")}
    clr = master._element.find(P + "clrMap")
    clr_map = dict(clr.attrib) if clr is not None else {}
    role = lambda name, default: scheme.get(clr_map.get(name, default)) or scheme.get(default)  # noqa: E731
    bg_node = master._element.find(f"{P}cSld/{P}bg")
    if bg_node is not None and bg_node.find(f".//{A}blipFill") is not None:
        bg_node = None  # a picture background: use the plain background colour of the theme
    bg = _colour(bg_node, scheme, clr_map) or role("bg1", "lt1") or "FFFFFF"
    styles = master._element.find(P + "txStyles")
    text = lambda name: _colour(styles.find(f"{P}{name}/{A}lvl1pPr/{A}defRPr/{A}solidFill"), scheme, clr_map) if styles is not None else None  # noqa: E731
    dark, light = scheme.get("dk1") or "111111", scheme.get("lt1") or "FFFFFF"
    readable = lambda c, least: c if c and contrast(c, bg) >= least else max((dark, light, "111111", "FFFFFF"), key=lambda x: contrast(x, bg))  # noqa: E731
    title, body = readable(text("titleStyle") or role("tx1", "dk1"), 4.5), readable(text("bodyStyle") or role("tx1", "dk1"), 4.5)

    accents = [scheme[f"accent{i}"] for i in range(1, 7) if scheme.get(f"accent{i}")]
    accent = next((a for a in accents if contrast(a, bg) >= 3), None)
    if accent is None:  # keep the brand hue, move it towards the text colour until it can be read
        accent = accents[0] if accents else title
        for step in range(1, 11):
            if contrast(accent, bg) >= 3:
                break
            accent = _mix(accent, title, step / 10)
    accent2 = next((a for a in accents if a != accent and contrast(a, bg) >= 1.5), None) or _mix(accent, title, 0.5)

    used = {}
    for key, tag in (("title", "majorFont"), ("body", "minorFont")):
        el = theme.find(f".//{A}{tag}/{A}latin")
        wanted = (el.get("typeface") if el is not None else "") or "Calibri"
        used[key] = {"wanted": wanted, "used": fonts.resolve(wanted) or pick_font(wanted)}
    return {"tokens": {"bg": bg, "title": title, "body": body, "accent": accent, "accent2": accent2,
                       "font_title": used["title"]["used"], "font_body": used["body"]["used"]},
            "fonts": used, "logo": _logo(prs)}


def settings_for(user_id: str, theme) -> dict | None:
    """Deck settings for 'brand:<id>', or None when it is not one of this user's templates."""
    from models import BrandTemplate
    if not isinstance(theme, str) or not theme.startswith(BRAND_PREFIX):
        return None
    row = BrandTemplate.query.filter_by(id=theme[len(BRAND_PREFIX):], user_id=user_id).first()
    return {"theme": theme, "brand": {"name": row.name, **row.data}} if row else None
