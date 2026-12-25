"""Resolve an image reference to bytes for the exporters. There is deliberately NO default/fallback
image: if an image cannot be fetched the slide is drawn without it."""
import io
import logging

log = logging.getLogger(__name__)


def image_bytes(src, owner_user_id: str | None = None) -> bytes | None:
    if isinstance(src, str):
        url = src
    elif isinstance(src, dict):
        url = src.get("url") or src.get("image_url")
    else:
        return None
    if not url:
        return None
    try:
        from services.prompt_safety import extract_asset_id_from_url
        asset_id = extract_asset_id_from_url(url)
        if asset_id:
            from urllib.parse import parse_qs, urlparse
            from models import VisualAsset
            from services import storage

            asset = VisualAsset.query.filter_by(id=asset_id).first()
            if not asset:
                return None
            tok = parse_qs(urlparse(url).query).get("token", [None])[0]
            authorized = False
            if owner_user_id is not None:
                authorized = (asset.user_id == owner_user_id)
            elif tok:
                authorized = storage.verify_signed_asset_token(asset.id, asset.user_id, tok)
            if not authorized:
                log.warning("Asset export access denied for asset %s (owner mismatch or invalid token)", asset_id)
                return None
            return storage.read_asset_file(asset.storage_key, asset.storage_provider)
    except Exception as e:  # noqa: BLE001
        log.debug("asset lookup failed: %s", e)
        return None
    try:
        from services import storage
        data = storage.get_or_cache_remote_image(url, timeout=20)
        if data and len(data) > 100:
            return data
    except Exception as e:  # noqa: BLE001
        log.warning("image fetch failed (%s): %s", url, e)
    return None


def to_png_or_jpeg(data: bytes, max_px: int | None = None) -> tuple[bytes, int, int] | None:
    """max_px: shrink the picture so its longest side is at most this, for a smaller file."""
    try:
        from PIL import Image

        from services.safe_image import open_image
        from services.storage import MAX_IMAGE_PIXELS
        prev_max = Image.MAX_IMAGE_PIXELS
        Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
        try:
            im = open_image(data)
            im.load()
            w, h = im.size
            if w <= 0 or h <= 0 or (w * h) > MAX_IMAGE_PIXELS:
                return None
            if max_px and max(w, h) > max_px:
                if im.mode == "P":
                    im = im.convert("RGBA")
                im.thumbnail((max_px, max_px))
                w, h = im.size
            has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
            if has_alpha:
                if im.mode != "RGBA":
                    im = im.convert("RGBA")
                out = io.BytesIO()
                im.save(out, "PNG", optimize=True)
                return out.getvalue(), w, h
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            out = io.BytesIO()
            im.save(out, "JPEG", quality=72 if max_px else 88)
            return out.getvalue(), w, h
        finally:
            Image.MAX_IMAGE_PIXELS = prev_max
    except Exception as e:  # noqa: BLE001
        log.warning("unreadable image: %s", e)
        return None
