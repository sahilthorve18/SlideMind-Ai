"""Pick a photo for a slide only when it is genuinely relevant. Every candidate is looked at by Gemini
vision and scored against the slide's message; below the threshold the slide simply gets no photo."""
import io
import logging
import os

from services import gemini

log = logging.getLogger(__name__)
MIN_SCORE = int(os.getenv("IMAGE_MIN_RELEVANCE", "70"))
MAX_CHECKS = 4


def _thumb_jpeg(url: str) -> bytes | None:
    try:
        from PIL import Image

        from services import storage
        data = storage.get_or_cache_remote_image(url, timeout=15)
        if not data or len(data) < 200:
            return None
        im = Image.open(io.BytesIO(data))
        im.thumbnail((640, 640))
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=80)
        return out.getvalue()
    except Exception as e:  # noqa: BLE001
        log.debug("thumb failed %s: %s", url, e)
        return None


def judge(image_jpeg: bytes, message: str, topic: str) -> dict:
    prompt = (
        "You judge whether a photo belongs on a presentation slide.\n"
        f"Deck topic: {topic}\nSlide message: {message}\n"
        "Score 0-100 how directly the picture illustrates THIS slide's message (not just the general area). "
        "Score <40 if it shows a flag, logo, watermark, text-heavy screenshot, unrelated people, or a different subject. "
        'Return JSON: {"score": int, "reason": str}')
    try:
        r = gemini.generate_json(prompt, temperature=0.0, images=[image_jpeg])
        return {"score": int(r.get("score", 0)), "reason": str(r.get("reason", ""))[:200]}
    except Exception as e:  # noqa: BLE001  - if the gate cannot run, we do NOT accept the image
        log.warning("image judge unavailable: %s", e)
        return {"score": 0, "reason": "relevance check unavailable"}


def theme_mask_for_slide(theme_name: str | None, slide_kind: str = "content", slide_pos: int = 1) -> str | None:
    """Return the creative image mask for a theme/slide combination, or None for unmasked rectangular framing."""
    tid = str(theme_name or "").strip().lower()
    if tid == "editorial_luxury":
        return "arch"
    if tid == "bold_dark_tech":
        return "diagonal"
    if tid == "vibrant_retro_modern":
        if int(slide_pos or 1) >= 2 and slide_kind not in ("title", "section") and int(slide_pos) % 2 == 0:
            return "polaroid"
        return "blob"
    return None


def _strip_mask_fields(image: dict) -> dict:
    """Return the clean unmasked image dict, restoring original_url if present."""
    clean = {k: v for k, v in dict(image or {}).items() if k not in ("mask", "masked_url", "asset_id", "width", "height")}
    if clean.get("original_url"):
        clean["url"] = clean.pop("original_url")
    return clean


def _store_masked_asset(masked_png: bytes, owner_user_id: str, mask_type: str, title: str = "") -> dict | None:
    """Persist a masked RGBA PNG as a VisualAsset with a signed /api/assets/... URL."""
    import hashlib
    import os
    from flask import has_app_context
    if not has_app_context() or not owner_user_id or not masked_png:
        return None
    try:
        from PIL import Image
        from database import db
        from models import VisualAsset
        from services import storage

        with Image.open(io.BytesIO(masked_png)) as im:
            mw, mh = im.size

        content_hash = hashlib.sha256(masked_png).hexdigest()
        existing = VisualAsset.query.filter_by(user_id=owner_user_id, content_hash=content_hash).first()
        if existing:
            signed = storage.absolute_asset_url(storage.build_secure_asset_url(existing.id, owner_user_id))
            return {"url": signed, "asset_id": existing.id, "width": existing.width or mw, "height": existing.height or mh}

        safe_name = f"masked_{mask_type}_{content_hash[:10]}.png"
        storage_key, provider = storage.save_asset_file(
            user_id=owner_user_id,
            original_filename=safe_name,
            data=masked_png,
            content_type="image/png",
        )
        asset = VisualAsset(
            user_id=owner_user_id,
            filename=os.path.basename(storage_key),
            original_filename=safe_name,
            file_type="png",
            mime_type="image/png",
            size_bytes=len(masked_png),
            content_hash=content_hash,
            storage_key=storage_key,
            storage_provider=provider,
            width=mw,
            height=mh,
            aspect_ratio=round(mw / max(mh, 1), 3),
            title=(title or f"Masked {mask_type} image")[:255],
            tags=["masked", mask_type],
            visual_category=f"masked_{mask_type}",
        )
        db.session.add(asset)
        db.session.flush()
        signed = storage.absolute_asset_url(storage.build_secure_asset_url(asset.id, owner_user_id))
        return {"url": signed, "asset_id": asset.id, "width": mw, "height": mh}
    except Exception as e:  # noqa: BLE001
        log.warning("Failed storing masked %s asset: %s", mask_type, e)
        return None


def _apply_theme_mask(orig_image: dict, mask_type: str | None, owner_user_id: str | None, cache: dict | None = None) -> dict:
    """Return unmasked image when mask_type is None, otherwise mask and persist as VisualAsset."""
    if not mask_type:
        return dict(orig_image)
    orig_url = orig_image.get("url") or ""
    cached = (cache or {}).get(mask_type)
    if isinstance(cached, dict) and cached.get("url") and cached.get("original_url") == orig_url:
        return dict(cached)
    if not owner_user_id or not orig_url:
        return dict(orig_image)
    try:
        from services.deck import image_masks, images
        raw = images.image_bytes(orig_image, owner_user_id=owner_user_id)
        if not raw:
            return dict(orig_image)
        masked_png = image_masks.apply_mask_bytes(raw, mask_type)
        stored = _store_masked_asset(masked_png, owner_user_id, mask_type, title=orig_image.get("title") or "")
        if not stored:
            return dict(orig_image)
        out = dict(orig_image)
        out["original_url"] = orig_url
        out["mask"] = mask_type
        out["url"] = stored["url"]
        out["asset_id"] = stored["asset_id"]
        out["width"] = stored["width"]
        out["height"] = stored["height"]
        return out
    except Exception as e:  # noqa: BLE001
        log.warning("Image mask '%s' skipped: %s", mask_type, e)
        return dict(orig_image)


def attach_image(slide, image: dict, flag: bool = True, theme: str | None = None, owner_user_id: str | None = None) -> dict:
    """Write image to BOTH slide.content['image'] and content['spec']['image'] (for composed slides),
    preserving the unmasked original in original_image and applying any creative theme mask as a VisualAsset."""
    c = dict(slide.content or {})
    orig_image = _strip_mask_fields(image)
    c["original_image"] = dict(orig_image)

    pres = getattr(slide, "presentation", None)
    eff_theme = theme or ((getattr(pres, "settings", None) or {}).get("theme") if pres else None)
    eff_uid = owner_user_id or (getattr(pres, "user_id", None) if pres else None)

    spec_in = c.get("spec") if isinstance(c.get("spec"), dict) else None
    slide_kind = (spec_in or {}).get("kind") or ("title" if getattr(slide, "position", 1) == 1 else "content")
    mask_type = theme_mask_for_slide(eff_theme, slide_kind, getattr(slide, "position", 1))
    cache = c.get("masked_images") if isinstance(c.get("masked_images"), dict) else {}
    final_image = _apply_theme_mask(orig_image, mask_type, eff_uid, cache=cache)
    if mask_type and final_image.get("mask") == mask_type:
        cache = {**cache, mask_type: final_image}
        c["masked_images"] = cache

    c["image"] = final_image
    if spec_in is not None:
        spec = dict(spec_in)
        spec["image"] = final_image
        spec["original_image"] = dict(orig_image)
        spec["visual_plan"] = "photo"
        c["spec"] = spec
        c["layout"] = "composed"
    elif c.get("layout") not in ("split_screen", "full_bleed_hero", "image_gallery"):
        c["layout"] = "split_screen"
    slide.content = c
    if flag:
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(slide, "content")
    return c



def _slide_asset_ids(slide) -> set[str]:
    """Extract all asset_ids referenced by a slide (active image, spec image, and masked_images cache)."""
    ids: set[str] = set()
    c = slide.content if isinstance(getattr(slide, "content", None), dict) else {}
    for img in (c.get("image"), (c.get("spec") or {}).get("image") if isinstance(c.get("spec"), dict) else None):
        if isinstance(img, dict) and img.get("asset_id"):
            ids.add(str(img["asset_id"]))
    cache = c.get("masked_images")
    if isinstance(cache, dict):
        for entry in cache.values():
            if isinstance(entry, dict) and entry.get("asset_id"):
                ids.add(str(entry["asset_id"]))
    return ids


def delete_unused_derived_assets(
    user_id: str | None,
    candidate_ids: set[str],
    exclude_slide_ids: set[str] | None = None,
    exclude_presentation_id: str | None = None,
) -> int:
    """Delete derived (visual_category='masked_*') VisualAssets that are no longer referenced by any slide."""
    if not user_id or not candidate_ids:
        return 0
    try:
        from database import db
        from models import Presentation, Slide, VisualAsset
        from services import storage

        excl_slides = set(exclude_slide_ids or ())
        # Collect still-referenced asset IDs across the user's remaining slides
        referenced: set[str] = set()
        q = (
            Slide.query.join(Presentation, Slide.presentation_id == Presentation.id)
            .filter(Presentation.user_id == user_id)
        )
        if exclude_presentation_id:
            q = q.filter(Presentation.id != exclude_presentation_id)
        for sl in q.all():
            if sl.id in excl_slides:
                continue
            referenced |= _slide_asset_ids(sl)

        deleted = 0
        for aid in list(candidate_ids):
            if aid in referenced:
                continue
            asset = VisualAsset.query.filter_by(id=aid, user_id=user_id).first()
            if not asset:
                continue
            cat = (asset.visual_category or "").lower()
            if not cat.startswith("masked_"):
                continue
            try:
                storage.delete_asset_file(asset.storage_key, asset.storage_provider)
            except Exception as e:  # noqa: BLE001
                log.warning("Failed deleting derived asset file %s: %s", aid, e)
            db.session.delete(asset)
            deleted += 1
        if deleted:
            db.session.flush()
        return deleted
    except Exception as e:  # noqa: BLE001
        log.warning("Derived asset cleanup failed: %s", e)
        return 0


def cleanup_slide_derived_assets(slide) -> int:
    """Delete any derived masked_* assets owned solely by this slide."""
    pres = getattr(slide, "presentation", None)
    uid = getattr(pres, "user_id", None) if pres else None
    return delete_unused_derived_assets(uid, _slide_asset_ids(slide), exclude_slide_ids={slide.id})


def cleanup_presentation_derived_assets(presentation) -> int:
    """Delete any derived masked_* assets owned solely by slides in this presentation."""
    uid = getattr(presentation, "user_id", None)
    cands: set[str] = set()
    for sl in getattr(presentation, "slides", []) or []:
        cands |= _slide_asset_ids(sl)
    return delete_unused_derived_assets(uid, cands, exclude_presentation_id=presentation.id)


def remask_presentation_images(presentation, flag: bool = True) -> None:
    """Re-apply the presentation's active theme mask (or restore clean originals) across all image slides,
    and delete any derived masked_* assets made obsolete by the theme change."""
    theme = (getattr(presentation, "settings", None) or {}).get("theme")
    uid = getattr(presentation, "user_id", None)
    old_ids: set[str] = set()
    slides_list = sorted(getattr(presentation, "slides", []) or [], key=lambda s: getattr(s, "position", 0))
    for slide in slides_list:
        old_ids |= _slide_asset_ids(slide)
        c = dict(slide.content or {})
        spec = c.get("spec") if isinstance(c.get("spec"), dict) else {}
        orig = c.get("original_image") or spec.get("original_image") or c.get("image") or spec.get("image")
        if isinstance(orig, dict) and orig.get("url"):
            # Clear obsolete mask cache entries before re-attaching under the new theme
            slide_kind = (spec or {}).get("kind") or ("title" if getattr(slide, "position", 1) == 1 else "content")
            new_mask = theme_mask_for_slide(theme, slide_kind, getattr(slide, "position", 1))
            cache = c.get("masked_images")
            if isinstance(cache, dict):
                kept = {k: v for k, v in cache.items() if new_mask and k == new_mask}
                if kept:
                    c["masked_images"] = kept
                else:
                    c.pop("masked_images", None)
                slide.content = c
            attach_image(slide, orig, flag=flag, theme=theme, owner_user_id=uid)
    if old_ids and uid:
        delete_unused_derived_assets(uid, old_ids)


def pick_image(message: str, query: str, topic: str, used_urls: set, user_id: str | None) -> dict | None:
    from services.deck import image_search as vi

    min_score = int(os.getenv("IMAGE_MIN_RELEVANCE", str(MIN_SCORE)))
    q = (query or message or topic).strip()
    if not q:
        return None
    brief = vi.VisualBrief(slide_title=message, main_message=message, key_concepts=q.split()[:6], required_visual_type="photograph",
                           search_keywords=[q], preferred_composition="split_right", aspect_ratio="any", visual_placement="right",
                           style="editorial", negative_space="balanced")
    try:
        cands = vi.retrieve_image_candidates(brief, already_used_urls=used_urls, limit_per_provider=4, user_id=user_id)
    except Exception as e:  # noqa: BLE001
        log.warning("image search failed: %s", e)
        cands = []

    checked = 0
    for cand in cands:
        if cand.image_url in used_urls:
            continue
        if checked >= MAX_CHECKS:
            break
        if cand.source == "User Uploads":
            score, reason = cand.score, cand.relevance_rationale
        else:
            jpg = _thumb_jpeg(cand.thumb_url or cand.image_url)
            if not jpg:
                continue
            checked += 1
            j = judge(jpg, message, topic)
            score, reason = j["score"], j["reason"]
        if score >= min_score:
            used_urls.add(cand.image_url)
            return {"url": cand.image_url, "thumb_url": cand.thumb_url, "title": cand.title, "source": cand.source,
                    "source_page": cand.source_page, "artist": cand.artist, "license": cand.license, "license_url": cand.license_url,
                    "relevance_score": score, "relevance_rationale": reason, "alt": cand.title or message}

    return None


def providers_status() -> dict:
    """Shown in the UI: which image sources are configured."""
    return {
        "unsplash": bool(os.getenv("UNSPLASH_ACCESS_KEY")),
        "pexels": bool(os.getenv("PEXELS_API_KEY")),
        "wikipedia": True,
        "wikimedia": True,
        "ai_flux": True,
    }
