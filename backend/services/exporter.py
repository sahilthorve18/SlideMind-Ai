"""Native PPTX / PDF export. Both formats are drawn from the same layout scenes (services/deck), so the
preview, the PowerPoint file and the PDF cannot drift apart. There are no fixed slide templates here."""
import os

from services.deck.adapter import build_scenes, to_4_3
from services.deck.render_pdf import scenes_to_pdf
from services.deck.render_pptx import scenes_to_pptx


COMPACT_PX = 1280  # longest side of a picture when a smaller file is asked for


def _scenes(presentation, aspect_ratio: str, compact: bool) -> list[dict]:
    scenes = build_scenes(presentation)
    if aspect_ratio == "4:3":
        scenes = to_4_3(scenes)
    if compact:
        for sc in scenes:
            for p in sc["items"]:
                if p["k"] == "image":
                    p["max_px"] = COMPACT_PX
    return scenes


def export_pptx(presentation, aspect_ratio: str = "16:9", notes: bool = True, compact: bool = False) -> bytes:
    animations = os.getenv("PPTX_ANIMATIONS", "1") != "0"
    scenes = _scenes(presentation, aspect_ratio, compact)
    if not notes:
        for sc in scenes:
            sc["notes"] = ""
    return scenes_to_pptx(scenes, presentation.title or "Presentation", animations, owner_user_id=presentation.user_id)


def export_pdf(presentation, aspect_ratio: str = "16:9", compact: bool = False) -> bytes:
    return scenes_to_pdf(_scenes(presentation, aspect_ratio, compact), presentation.title or "Presentation", owner_user_id=presentation.user_id)
