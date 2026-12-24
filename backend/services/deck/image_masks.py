"""Pillow image-masking helpers for SlideMind AI creative templates.

Produces transparent RGBA PNGs matching the React creative template masks:
- arch: Editorial Luxury tall arched window
- diagonal: Bold Dark Tech diagonal-cut frame with optional neon rim
- blob: Vibrant Retro-Modern organic wavy Canva blob
- polaroid: Tilted white Polaroid frame with soft drop shadow
"""
from __future__ import annotations

import io
import math
from typing import Literal, Tuple
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from services.safe_image import open_image

MaskType = Literal["arch", "diagonal", "blob", "polaroid"]


def _fit_cover(img: Image.Image, size: Tuple[int, int]) -> Image.Image:
    return ImageOps.fit(img.convert("RGBA"), size, method=Image.Resampling.LANCZOS)


def mask_arch(img: Image.Image, size: Tuple[int, int] = (820, 1060)) -> Image.Image:
    fitted = _fit_cover(img, size)
    w, h = size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    radius = w // 2
    draw.pieslice([0, 0, w, w], start=180, end=360, fill=255)
    draw.rectangle([0, radius, w, h], fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)
    return out


def mask_diagonal(
    img: Image.Image,
    size: Tuple[int, int] = (880, 1100),
    rim_color: Tuple[int, int, int, int] = (34, 242, 255, 255),
    rim_width: int = 8,
) -> Image.Image:
    w, h = size
    fitted = _fit_cover(img, size)
    poly = [
        (int(w * 0.34), 0),
        (w, 0),
        (w, int(h * 0.76)),
        (int(w * 0.68), h),
        (0, h),
        (0, int(h * 0.24)),
    ]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(poly, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)
    if rim_width > 0:
        rim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(rim).polygon(poly, outline=rim_color, width=rim_width)
        out = Image.alpha_composite(out, rim)
    return out


def mask_blob(img: Image.Image, size: Tuple[int, int] = (960, 960)) -> Image.Image:
    w, h = size
    fitted = _fit_cover(img, size)
    cx, cy = w / 2.0, h / 2.0
    base_r = min(w, h) * 0.41
    points = []
    steps = 180
    for i in range(steps):
        theta = (2 * math.pi * i) / steps
        r = base_r * (1.0 + 0.08 * math.sin(6 * theta) + 0.04 * math.cos(3 * theta))
        points.append((cx + r * math.cos(theta), cy + r * math.sin(theta)))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=1.2))
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(fitted, (0, 0), mask)
    return out


def mask_polaroid(
    img: Image.Image,
    photo_size: Tuple[int, int] = (540, 520),
    angle: float = -5.0,
) -> Image.Image:
    pw, ph = photo_size
    border = 32
    bottom_chin = 112
    card_w = pw + border * 2
    card_h = ph + border + bottom_chin
    card = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
    card.paste(_fit_cover(img, (pw, ph)), (border, border))

    pad = 80
    canvas = Image.new("RGBA", (card_w + pad * 2, card_h + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 85))
    canvas.paste(shadow, (pad + 14, pad + 18))
    canvas = canvas.filter(ImageFilter.GaussianBlur(radius=18))
    canvas.paste(card, (pad, pad), card)
    return canvas.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)


def apply_mask_bytes(image_bytes: bytes, mask_type: MaskType) -> bytes:
    """Apply a named creative mask and return transparent PNG bytes."""
    with open_image(image_bytes) as src:
        if mask_type == "arch":
            result = mask_arch(src)
        elif mask_type == "diagonal":
            result = mask_diagonal(src)
        elif mask_type == "blob":
            result = mask_blob(src)
        elif mask_type == "polaroid":
            result = mask_polaroid(src)
        else:
            raise ValueError(f"Unsupported mask_type: {mask_type}")
    buf = io.BytesIO()
    result.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
