"""Opens image bytes that came from a visitor or the web."""
import io

from PIL import Image

# Pillow can read dozens of formats, and most of its security holes are in the rare ones. These are all SlideMind needs.
FORMATS = ("PNG", "JPEG", "WEBP", "GIF")


def open_image(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data), formats=FORMATS)
