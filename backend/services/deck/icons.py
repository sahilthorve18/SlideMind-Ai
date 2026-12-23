"""Line icons (Lucide, ISC licence; see assets/icons-LICENSE.txt and scripts/build_icons.py)."""
import functools
import json
from pathlib import Path


@functools.lru_cache(maxsize=1)
def all_icons() -> dict[str, str]:
    """{name: path of absolute M/L/C/Z commands on a 24x24 grid}"""
    return json.loads((Path(__file__).resolve().parents[2] / "assets" / "icons.json").read_text(encoding="utf-8"))


def commands(d: str) -> list[tuple]:
    """[("M", x, y), ("C", x1, y1, x2, y2, x, y), ("Z",), ...]"""
    out: list[list] = []
    for tok in d.split():
        if tok.isalpha():
            out.append([tok])
        else:
            out[-1].append(float(tok))
    return [tuple(c) for c in out]
