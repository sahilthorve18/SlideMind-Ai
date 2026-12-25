"""REST endpoints for user visual assets, uploads, and secure asset delivery."""
import hashlib
import io
import logging
import os
from typing import Any, Dict

from flask import Blueprint, Response, g, request, send_file

from database import db
from models import VisualAsset
from services import storage
from services.prompt_safety import sanitize_filename
from utils.http import fail, json_body, ok, require_auth, user_from_token

log = logging.getLogger(__name__)

bp = Blueprint("assets", __name__, url_prefix="/api/assets")

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": "jpeg",
    "image/jpg": "jpeg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


DERIVED_CATEGORY_PREFIX = "masked_"


def is_derived_asset(asset: VisualAsset) -> bool:
    """Derived assets (e.g. theme-masked PNGs) use visual_category='masked_*' with no schema migration."""
    cat = (getattr(asset, "visual_category", None) or "").lower()
    return cat.startswith(DERIVED_CATEGORY_PREFIX)


def _non_derived_filter():
    from sqlalchemy import or_
    return or_(
        VisualAsset.visual_category.is_(None),
        ~VisualAsset.visual_category.like(f"{DERIVED_CATEGORY_PREFIX}%"),
    )


def user_asset_quota_bytes(user_id: str) -> int:
    """Total storage bytes counted against a user's visual-asset quota (excludes derived masked_* assets)."""
    from sqlalchemy import func
    total = (
        db.session.query(func.coalesce(func.sum(VisualAsset.size_bytes), 0))
        .filter(VisualAsset.user_id == user_id)
        .filter(_non_derived_filter())
        .scalar()
    )
    return int(total or 0)


def _asset_dict(a: VisualAsset) -> Dict[str, Any]:
    secure_url = storage.absolute_asset_url(storage.build_secure_asset_url(a.id, a.user_id))
    return {
        "id": a.id,
        "filename": a.filename,
        "original_filename": a.original_filename,
        "file_type": a.file_type,
        "mime_type": a.mime_type,
        "size_bytes": a.size_bytes,
        "storage_provider": a.storage_provider,
        "width": a.width,
        "height": a.height,
        "aspect_ratio": a.aspect_ratio,
        "title": a.title,
        "description": a.description,
        "tags": a.tags or [],
        "visual_category": a.visual_category,
        "is_company_logo": a.is_company_logo,
        "is_product_photo": a.is_product_photo,
        "secure_url": secure_url,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


@bp.post("/upload")
@require_auth
def upload_asset():
    """Uploads a user visual asset (logo, diagram, product photo, graphic).
    Stores persistently, analyzes dimensions & tags, and returns asset metadata.
    """
    f = request.files.get("file")
    if not f or not f.filename:
        return fail("invalid_request", "Attach a valid image file in the 'file' field.", 400)

    safe_original_name = sanitize_filename(f.filename, fallback="asset.png")

    # Validate mime type header / extension pre-check (SVG explicitly disallowed to prevent XSS)
    mime = (f.mimetype or "").lower()
    if mime not in ALLOWED_IMAGE_TYPES:
        ext = os.path.splitext(safe_original_name)[1].lower()
        if ext in (".jpg", ".jpeg"):
            mime = "image/jpeg"
        elif ext == ".png":
            mime = "image/png"
        elif ext == ".webp":
            mime = "image/webp"
        elif ext == ".gif":
            mime = "image/gif"
        else:
            return fail("unsupported_media_type", f"Unsupported image type. Allowed: {list(ALLOWED_IMAGE_TYPES.keys())}", 415)

    data = f.read()
    if not data:
        return fail("invalid_request", "The uploaded file is empty.", 400)

    max_mb = 20
    if len(data) > max_mb * 1024 * 1024:
        return fail("file_too_large", f"Image exceeds maximum size of {max_mb}MB.", 413)

    from services import limits
    err = limits.storage_full_error()
    if err:
        return err

    # Verify actual image bytes with Pillow before persisting to storage
    try:
        img_info = storage.validate_raster_image_bytes(data)
    except ValueError as e:
        return fail("unsupported_media_type", str(e), 422)

    mime = img_info.get("mime_type") or mime
    content_hash = hashlib.sha256(data).hexdigest()

    # Check for deduplication
    existing = VisualAsset.query.filter_by(user_id=g.user.id, content_hash=content_hash).first()
    if existing:
        return ok({**_asset_dict(existing), "duplicate": True}, 200)

    err = limits.asset_quota_error(g.user, len(data))
    if err:
        return err

    # Save to persistent storage backend
    try:
        storage_key, provider = storage.save_asset_file(
            user_id=g.user.id,
            original_filename=safe_original_name,
            data=data,
            content_type=mime,
        )
    except Exception as e:
        log.error("Failed storing asset file: %s", e)
        return fail("storage_error", "Failed to store image in persistent storage.", 500)

    # Extract tags & classification
    meta = storage.extract_visual_metadata_and_tags(safe_original_name, data, img_info)

    asset = VisualAsset(
        user_id=g.user.id,
        filename=os.path.basename(storage_key),
        original_filename=safe_original_name,
        file_type=img_info.get("format", ALLOWED_IMAGE_TYPES.get(mime, "png")),
        mime_type=mime,
        size_bytes=len(data),
        content_hash=content_hash,
        storage_key=storage_key,
        storage_provider=provider,
        width=img_info.get("width"),
        height=img_info.get("height"),
        aspect_ratio=img_info.get("aspect_ratio"),
        title=meta.get("title") or safe_original_name,
        description=meta.get("description"),
        tags=meta.get("tags") or [],
        visual_category=meta.get("category", "general"),
        is_company_logo=meta.get("is_logo", False),
        is_product_photo=meta.get("is_product", False),
    )

    db.session.add(asset)
    db.session.commit()

    return ok({**_asset_dict(asset), "duplicate": False}, 201)


@bp.get("")
@require_auth
def list_assets():
    """Lists user-uploaded visual assets, excluding internal derived (masked_*) assets."""
    category = request.args.get("category")
    q = VisualAsset.query.filter_by(user_id=g.user.id).filter(_non_derived_filter())
    if category:
        if category.lower().startswith(DERIVED_CATEGORY_PREFIX):
            return ok([])
        q = q.filter_by(visual_category=category)
    assets = q.order_by(VisualAsset.created_at.desc()).all()
    return ok([_asset_dict(a) for a in assets])


@bp.get("/<asset_id>/view")
def view_asset(asset_id: str):
    """Secure proxy for serving user asset bytes.
    Secured by either:
    1. A valid Authorization Bearer token header from the asset owner.
    2. A cryptographically signed HMAC URL token (?token=...).
    Prevents guessable public URLs while allowing Google Slides API and canvas rendering.
    """
    asset = VisualAsset.query.filter_by(id=asset_id).first()
    if not asset:
        return fail("not_found", "Asset not found.", 404)

    # Authentication check
    authorized = False

    # Check 1: Signed URL token
    token = request.args.get("token")
    if token and storage.verify_signed_asset_token(asset.id, asset.user_id, token):
        authorized = True

    # Check 2: Session Bearer token
    if not authorized:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            viewer, _ = user_from_token(auth_header[7:].strip())
            authorized = viewer is not None and viewer.id == asset.user_id

    if not authorized:
        return fail("unauthorized", "Access denied. A valid authorization token or signature is required.", 401)

    try:
        data = storage.read_asset_file(asset.storage_key, asset.storage_provider)
    except FileNotFoundError:
        return fail("not_found", "Image content could not be located in storage.", 404)
    except Exception as e:
        log.error("Failed reading asset %s: %s", asset_id, e)
        return fail("storage_error", "Failed retrieving image from storage.", 500)

    safe_disp = sanitize_filename(asset.original_filename, fallback="asset")
    resp = Response(data, mimetype=asset.mime_type or "image/png")
    resp.headers["Cache-Control"] = "private, max-age=86400"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Security-Policy"] = "default-src 'none'"
    resp.headers["Content-Disposition"] = f'inline; filename="{safe_disp}"'
    return resp


@bp.delete("/<asset_id>")
@require_auth
def delete_asset(asset_id: str):
    """Deletes an asset from database and storage."""
    asset = VisualAsset.query.filter_by(id=asset_id, user_id=g.user.id).first()
    if not asset:
        return fail("not_found", "Asset not found.", 404)

    storage.delete_asset_file(asset.storage_key, asset.storage_provider)
    db.session.delete(asset)
    db.session.commit()
    return ok({"deleted": asset_id})
