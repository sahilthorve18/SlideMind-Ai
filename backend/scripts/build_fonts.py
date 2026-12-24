"""Rebuild the bundled deck fonts from github.com/google/fonts (all SIL Open Font License).

    pip install fonttools brotli requests
    python scripts/build_fonts.py <empty download folder>

Writes backend/assets/fonts/*.ttf (measuring, PDF, PowerPoint embedding), their licences, and the same files as
woff2 for the web preview in frontend/public/deck-fonts/. Only needed when a font is added.
"""
import re
import sys
from pathlib import Path
from urllib.parse import quote

import requests
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parents[2]
OUT, WEB = ROOT / "backend/assets/fonts", ROOT / "frontend/public/deck-fonts"
RAW = "https://raw.githubusercontent.com/google/fonts/main/ofl"
LATIN = {
    "Inter": "inter", "Plus Jakarta Sans": "plusjakartasans", "Syne": "syne", "Playfair": "playfair",
    "Space Grotesk": "spacegrotesk", "Cormorant Garamond": "cormorantgaramond", "Archivo": "archivo", "Literata": "literata",
    "JetBrains Mono": "jetbrainsmono", "Exo 2": "exo2", "Bodoni Moda": "bodonimoda", "Outfit": "outfit", "Newsreader": "newsreader",
    "Fraunces": "fraunces", "Manrope": "manrope", "Source Serif 4": "sourceserif4", "Work Sans": "worksans",
    "Montserrat": "montserrat", "DM Sans": "dmsans", "Open Sans": "opensans",
}
INDIC = {f"Noto Sans {s}": "notosans" + s.lower() for s in
         ("Devanagari", "Bengali", "Tamil", "Telugu", "Gujarati", "Kannada", "Malayalam", "Gurmukhi")}
CHARS = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x218, 0x219, 0x21A, 0x21B, *range(0x2010, 0x2028), 0x2030, 0x2032, 0x2033, 0x2039, 0x203A,
         0x2044, *range(0x2070, 0x208F), *range(0x20A0, 0x20C1), 0x2122, *range(0x2190, 0x2194), 0x2212, 0x2215, 0x221E, 0x2248, 0x2260,
         0x2264, 0x2265, 0x25CF, 0x2713]


def fetch(url: str, to: Path) -> Path:
    if not to.exists():
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        to.write_bytes(r.content)
    return to


def sources(slug: str, cache: Path) -> list[Path]:
    meta = fetch(f"{RAW}/{slug}/METADATA.pb", cache / f"{slug}.pb").read_text(encoding="utf-8")
    names = list(dict.fromkeys(re.findall(r'filename: "([^"]+\.ttf)"', meta)))
    return [fetch(f"{RAW}/{slug}/{quote(n)}", cache / n) for n in names]


def rename(font: TTFont, family: str, bold: bool, italic: bool) -> None:
    """One family with the four classic styles, which is what PowerPoint links bold and italic to."""
    style = {(0, 0): "Regular", (1, 0): "Bold", (0, 1): "Italic", (1, 1): "Bold Italic"}[(int(bold), int(italic))]
    name = font["name"]
    for i in (16, 17, 21, 22, 25):
        name.removeNames(nameID=i)
    ps = f"{family.replace(' ', '')}-{style.replace(' ', '')}"
    for i, v in ((1, family), (2, style), (3, ps), (4, f"{family} {style}".replace(" Regular", "")), (6, ps)):
        name.removeNames(nameID=i)
        name.setName(v, i, 3, 1, 0x409)
    os2 = font["OS/2"]
    os2.usWeightClass, os2.fsType = (700 if bold else 400), 0
    os2.fsSelection = (os2.fsSelection & ~0x61) | (0x20 if bold else 0) | (0x01 if italic else 0) | (0 if bold or italic else 0x40)
    font["head"].macStyle = (1 if bold else 0) | (2 if italic else 0)


def lining_digits(font: TTFont) -> None:
    """Some text faces default to old-style figures (small, dropping below the line), which look wrong in a big number."""
    gsub = font["GSUB"].table if "GSUB" in font else None
    if gsub is None:
        return
    swap = {}
    for rec in gsub.FeatureList.FeatureRecord:
        if rec.FeatureTag == "lnum":
            for i in rec.Feature.LookupListIndex:
                for st in gsub.LookupList.Lookup[i].SubTable:
                    swap.update(getattr(getattr(st, "ExtSubTable", st), "mapping", {}))
    for table in font["cmap"].tables:
        for ch in range(0x30, 0x3A):
            if swap.get(table.cmap.get(ch)):
                table.cmap[ch] = swap[table.cmap[ch]]


def build(family: str, slug: str, cache: Path, italics: bool, unicodes) -> None:
    files = sources(slug, cache)
    licence = fetch(f"{RAW}/{slug}/OFL.txt", cache / f"{slug}-OFL.txt").read_text(encoding="utf-8")
    if re.search(r"with Reserved Font Name", licence.split("This Font Software is licensed")[0], re.I):
        print("  SKIPPED, reserved name does not allow a subset:", family)
        return
    base = family.replace(" ", "")
    (OUT / "licenses" / f"{base}-OFL.txt").write_text(licence, encoding="utf-8", newline="\n")
    for italic in ((False, True) if italics else (False,)):
        for bold in (False, True):
            pool = [f for f in files if ("Italic" in f.name) == italic]
            variable = next((f for f in pool if "[" in f.name), None)
            if variable:
                font = TTFont(variable)
                axes = {a.axisTag: a for a in font["fvar"].axes}
                loc = {t: a.defaultValue for t, a in axes.items()}
                loc["wght"] = min(max(700 if bold else 400, axes["wght"].minValue), axes["wght"].maxValue)
                if "opsz" in axes:  # slides are read large
                    loc["opsz"] = min(max(48, axes["opsz"].minValue), axes["opsz"].maxValue)
                font = instancer.instantiateVariableFont(font, loc)
            else:
                want = f"-{'Bold' if bold else ('' if italic else 'Regular')}{'Italic' if italic else ''}.ttf"
                hit = next((f for f in pool if f.name.endswith(want)), None)
                if not hit:
                    continue
                font = TTFont(hit)
            lining_digits(font)
            opt = subset.Options(layout_features=["*"] if unicodes is None else ["kern", "liga", "mark", "mkmk", "ccmp", "locl"], name_IDs=["*"],
                                 notdef_outline=True, glyph_names=False, hinting=False)
            sub = subset.Subsetter(opt)
            sub.populate(unicodes=unicodes or list(font.getBestCmap()))
            sub.subset(font)
            rename(font, family, bold, italic)
            stem = f"{base}-{'Bold' if bold else ''}{'Italic' if italic else ''}".rstrip("-") if (bold or italic) else f"{base}-Regular"
            font.save(OUT / f"{stem}.ttf")
            font.flavor = "woff2"
            font.save(WEB / f"{stem}.woff2")


def write_css() -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from services.deck.fonts import _families
    rows = []
    for p in sorted(WEB.glob("*.woff2")):
        base, style = p.stem.split("-")
        rows.append(f"@font-face{{font-family:'Deck {_families()[base.lower()]}';src:url('/deck-fonts/{p.name}') format('woff2');"
                    f"font-weight:{700 if 'Bold' in style else 400};font-style:{'italic' if 'Italic' in style else 'normal'};font-display:swap}}")
    (ROOT / "frontend/src/deck-fonts.css").write_text(
        "/* Written by backend/scripts/build_fonts.py: the same fonts the exported files use. A browser downloads only the ones a slide "
        "needs. */\n" + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")


def main(cache: Path) -> None:
    (OUT / "licenses").mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[2:])
    for family, slug in {**LATIN, **INDIC}.items():
        if only and slug not in only:
            continue
        print(family, flush=True)
        build(family, slug, cache, family in LATIN, CHARS if family in LATIN else None)
    write_css()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
