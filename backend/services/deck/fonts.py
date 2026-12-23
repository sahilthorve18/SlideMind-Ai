"""The fonts a deck uses. One set of bundled files (SIL Open Font License, see assets/fonts/licenses) is used to measure
text, to draw the PDF, to embed in the PowerPoint file and for the web preview, so all of them break lines alike.
Rebuild or add fonts with scripts/build_fonts.py."""
import functools
import struct
import threading
from pathlib import Path

DIR = Path(__file__).resolve().parents[2] / "assets" / "fonts"
SANS, SERIF, MONO = "Inter", "Source Serif 4", "JetBrains Mono"
ALIASES = {"helvetica neue": SANS, "helvetica": SANS, "arial": SANS, "sf pro display": SANS, "sf pro text": SANS, "system-ui": SANS,
           "calibri": SANS, "georgia": SERIF, "consolas": MONO, "times new roman": SERIF,
           # these reserve their name, so a reduced copy may not be shipped under it: closest free relatives
           "playfair display": "Playfair", "stix two text": "Literata", "orbitron": "Exo 2", "ibm plex mono": MONO}
_SCRIPTS = ((0x0900, 0x097F, "Devanagari"), (0xA8E0, 0xA8FF, "Devanagari"), (0x0980, 0x09FF, "Bengali"), (0x0A00, 0x0A7F, "Gurmukhi"),
            (0x0A80, 0x0AFF, "Gujarati"), (0x0B80, 0x0BFF, "Tamil"), (0x0C00, 0x0C7F, "Telugu"), (0x0C80, 0x0CFF, "Kannada"),
            (0x0D00, 0x0D7F, "Malayalam"))
LANG_TAGS = {"Devanagari": "hi-IN", "Bengali": "bn-IN", "Gurmukhi": "pa-IN", "Gujarati": "gu-IN", "Tamil": "ta-IN", "Telugu": "te-IN",
             "Kannada": "kn-IN", "Malayalam": "ml-IN"}
_lock = threading.Lock()


def _stem(family: str) -> str:
    return family.replace(" ", "")


def file_for(family: str, bold=False, italic=False) -> Path | None:
    """The file for a style, or None when the family has no such file (many have no italic)."""
    style = ("Bold" if bold else "") + ("Italic" if italic else "") or "Regular"
    p = DIR / f"{_stem(family)}-{style}.ttf"
    return p if p.exists() else None


@functools.lru_cache(maxsize=None)
def bundled(family: str) -> bool:
    return file_for(family) is not None


@functools.lru_cache(maxsize=None)
def _families() -> dict[str, str]:
    """{lower-case name without spaces: name as used in PowerPoint}"""
    from reportlab.pdfbase.ttfonts import TTFontFile
    out = {}
    for p in DIR.glob("*-Regular.ttf"):
        name = TTFontFile(str(p)).familyName
        name = name.decode() if isinstance(name, bytes) else str(name)
        out[p.name.split("-")[0].lower()] = name
    return out


def resolve(name: str) -> str | None:
    """A bundled family for a font name, or None."""
    key = str(name or "").strip().strip("'\"").lower()
    return ALIASES.get(key) or _families().get(key.replace(" ", ""))


@functools.lru_cache(maxsize=None)
def pdf_font(family: str, bold=False, italic=False) -> str:
    """Registers the file with reportlab on first use and returns its internal name."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    path = (file_for(family, bold, italic) or file_for(family, bold) or file_for(family) or file_for(SANS, bold))
    name = "SM-" + path.stem
    with _lock:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(path)))
    return name


@functools.lru_cache(maxsize=None)
def _chars(family: str):
    from reportlab.pdfbase import pdfmetrics
    return pdfmetrics.getFont(pdf_font(family)).face.charToGlyph


def script_of(ch: str) -> str | None:
    o = ord(ch)
    if o < 0x0900:
        return None
    return next((s for a, b, s in _SCRIPTS if a <= o <= b), None)


def script_in(text: str) -> str | None:
    """The first Indian script used in the text."""
    return next((s for s in map(script_of, text) if s), None)


def runs(text: str, family: str) -> list[tuple[str, str]]:
    """Split text into (family, piece) so every character has a font that contains it: Hindi inside an English line, or a
    rupee sign the display font lacks."""
    family = family if bundled(family) else (resolve(family) or SANS)
    out: list[list[str]] = []
    for ch in text:
        script = script_of(ch)
        if script:
            f = f"Noto Sans {script}"
        elif out and (ch.isspace() or ch in "\u200c\u200d"):
            f = out[-1][0]
        elif ord(ch) in _chars(family):
            f = family
        else:
            f = SANS
        if out and out[-1][0] == f:
            out[-1][1] += ch
        else:
            out.append([f, ch])
    return [(f, s) for f, s in out]


def is_shaped(family: str) -> bool:
    """Indian scripts need their letters joined and reordered."""
    return family.startswith("Noto Sans ")


def shaped(piece: str, pdf_name: str, size: float):
    """The piece with its letters joined, ready for reportlab's drawString (plain text if the shaping library is missing)."""
    from reportlab.pdfbase import pdfmetrics, ttfonts
    if not pdfmetrics.getFont(pdf_name).shapable:
        return piece
    return ttfonts.shapeStr(piece, pdf_name, size)


@functools.lru_cache(maxsize=40000)
def width_em(text: str, family: str, bold=False, italic=False) -> float:
    """Width of the text at size 1."""
    from reportlab.pdfbase import pdfmetrics
    total = 0.0
    for f, piece in runs(text, family):
        name = pdf_font(f, bold, italic)
        if is_shaped(f):
            shaped = _shape(piece, name)
            if shaped is not None:
                total += shaped
                continue
        total += pdfmetrics.stringWidth(piece, name, 1000) / 1000.0
    return total


def _shape(piece: str, pdf_name: str) -> float | None:
    """Advance of a shaped run at size 1; None if the shaping library is missing (then plain widths are used, a little too wide)."""
    try:
        import uharfbuzz as hb
    except ImportError:
        return None
    font, upem = _hb_font(pdf_name)
    buf = hb.Buffer()
    buf.add_str(piece)
    buf.guess_segment_properties()
    hb.shape(font, buf)
    return sum(p.x_advance for p in buf.glyph_positions) / upem


@functools.lru_cache(maxsize=None)
def _hb_font(pdf_name: str):
    import uharfbuzz as hb
    face = hb.Face(hb.Blob.from_file_path(str(DIR / f"{pdf_name[3:]}.ttf")))
    return hb.Font(face), face.upem


@functools.lru_cache(maxsize=64)
def eot(path: Path) -> bytes:
    """The font wrapped the way PowerPoint stores embedded fonts (an uncompressed Embedded OpenType file)."""
    d = path.read_bytes()
    tables = {}
    for i in range(struct.unpack(">H", d[4:6])[0]):
        tag, _, off, length = struct.unpack(">4sIII", d[12 + 16 * i:28 + 16 * i])
        tables[tag.decode()] = d[off:off + length]
    os2, name = tables["OS/2"], tables["name"]
    count, strings = struct.unpack(">HH", name[2:6])
    texts = {}
    for i in range(count):
        plat, enc, lang, nid, length, off = struct.unpack(">6H", name[6 + 12 * i:18 + 12 * i])
        if (plat, enc, lang) == (3, 1, 0x409):
            texts[nid] = name[strings + off:strings + off + length].decode("utf-16-be").encode("utf-16-le")

    def field(nid):
        s = texts.get(nid, b"")
        return struct.pack("<H", len(s)) + s

    version, weight, selection = struct.unpack(">H", os2[:2])[0], struct.unpack(">H", os2[4:6])[0], struct.unpack(">H", os2[62:64])[0]
    ranges = struct.unpack(">4I", os2[42:58])
    pages = struct.unpack(">2I", os2[78:86]) if version >= 1 and len(os2) >= 86 else (1, 0)
    checksum = struct.unpack(">I", tables["head"][8:12])[0]
    body = struct.pack("<III", len(d), 0x00020001, 0) + os2[32:42] + struct.pack("<BBIHH", 1, selection & 1, weight, 0, 0x504C)
    body += struct.pack("<7I", *ranges, *pages, checksum) + b"\0" * 16
    body += b"\0\0" + field(1) + b"\0\0" + field(2) + b"\0\0" + field(5) + b"\0\0" + field(4) + b"\0\0" + struct.pack("<H", 0) + d
    return struct.pack("<I", len(body) + 4) + body
