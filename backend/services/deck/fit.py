"""Text measurement and fitting, with the same font files the deck is exported in."""
from . import fonts

MIN = {"title": 32, "body": 18, "detail": 14, "caption": 12}
# room for the small differences between PowerPoint, browsers and PDF, and for a viewer that swaps the font
SAFETY = 1.03
_KINDS = {False: fonts.SANS, None: fonts.SANS, True: fonts.SERIF, "mono": fonts.MONO}


def text_width_in(text: str, size_pt: float, bold=False, serif=False) -> float:
    """serif: a font family name, or False (sans) | True (serif) | "mono"."""
    return fonts.width_em(str(text), _KINDS.get(serif, serif), bool(bold)) * size_pt / 72.0 * SAFETY


def wrap(text: str, width_in: float, size_pt: float, bold=False, serif=False) -> list[str]:
    lines: list[str] = []
    for para in str(text).split("\n"):
        words, cur = para.split(), ""
        if not words:
            lines.append("")
            continue
        for w in words:
            trial = (cur + " " + w).strip()
            if text_width_in(trial, size_pt, bold, serif) <= width_in or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def height_in(n_lines: int, size_pt: float, spacing: float = 1.2) -> float:
    return n_lines * size_pt * spacing / 72.0


def fit(text: str, w: float, h: float, max_size: float, min_size: float, bold=False, serif=False, spacing=1.2):
    """Largest size in [min,max] whose wrapped text fits (w x h inches). Returns (size, lines, overflow)."""
    size = float(max_size)
    pad = 0.0
    while size >= min_size - 1e-6:
        lines = wrap(text, w - pad, size, bold, serif)
        if height_in(len(lines), size, spacing) <= h + 1e-6 and all(
                text_width_in(l, size, bold, serif) <= w + 1e-6 for l in lines):
            return size, lines, False
        size -= 1
    size = float(min_size)
    return size, wrap(text, w, size, bold, serif), True


def truncate_to_fit(text: str, w: float, h: float, size: float, bold=False, serif=False, spacing=1.2) -> str:
    """Last resort: cut at a word boundary so it fits at the minimum size (never shrink below minimum)."""
    words = text.split()
    while words:
        cand = " ".join(words)
        if height_in(len(wrap(cand, w, size, bold, serif)), size, spacing) <= h + 1e-6:
            return cand if len(words) == len(text.split()) else cand.rstrip(",;:- ") + "…"
        words.pop()
    return ""
