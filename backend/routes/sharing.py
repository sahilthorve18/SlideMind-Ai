"""Public read-only links to a deck (off until the owner turns one on) and the user's own .pptx templates."""
import hashlib
import os
import secrets

from flask import Blueprint, g, request

from database import db
from models import BrandTemplate, Presentation, ShareLink, VisualAsset
from services import storage
from utils.http import fail, ok, require_auth

bp = Blueprint("sharing", __name__, url_prefix="/api")
MAX_TEMPLATES = 10


def _deck(pid):
    return Presentation.query.filter_by(id=pid, user_id=g.user.id).first()


@bp.route("/presentation/<pid>/share", methods=["GET", "POST", "DELETE"])
@require_auth
def share_link(pid):
    """GET: the current link or null. POST: turn the link on. DELETE: turn it off; that address never works again."""
    if not _deck(pid):
        return fail("not_found", "Presentation not found.", 404)
    link = ShareLink.query.filter_by(presentation_id=pid).first()
    if request.method == "POST" and not link:
        link = ShareLink(presentation_id=pid, token=secrets.token_urlsafe(24))
        db.session.add(link)
        db.session.commit()
    elif request.method == "DELETE" and link:
        db.session.delete(link)
        db.session.commit()
        link = None
    return ok({"token": link.token if link else None})


@bp.get("/public/deck/<token>")
def public_deck(token):
    """What anyone with the link sees: the drawn slides. No speaker notes, sources data, settings or owner."""
    from routes.presentations import _scenes
    link = ShareLink.query.filter_by(token=token).first() if len(token) <= 64 else None
    p = db.session.get(Presentation, link.presentation_id) if link else None
    if not p:
        return fail("not_found", "This link does not work any more. Ask the person who shared it for a new one.", 404)
    ordered = sorted(p.slides, key=lambda s: s.position)
    slides = [{"position": s.position, "title": s.title, "scene": {k: v for k, v in sc.items() if k not in ("notes", "warnings")}}
              for s, sc in zip(ordered, _scenes(p)) if sc]
    body, status = ok({"title": p.title, "slides": slides})
    body.headers["X-Robots-Tag"] = "noindex, nofollow"
    body.headers["Cache-Control"] = "no-store"
    return body, status


def _template_dict(t: BrandTemplate) -> dict:
    return {"id": f"brand:{t.id}", "name": t.name, "tokens": t.data["tokens"], "fonts": t.data.get("fonts"), "has_logo": bool(t.data.get("logo"))}


@bp.get("/templates/mine")
@require_auth
def list_templates():
    rows = BrandTemplate.query.filter_by(user_id=g.user.id).order_by(BrandTemplate.created_at.desc()).all()
    return ok([_template_dict(t) for t in rows])


@bp.post("/templates/mine")
@require_auth
def upload_template():
    from services.deck import brand
    from services.prompt_safety import sanitize_filename
    f = request.files.get("file")
    if not f or not f.filename:
        return fail("invalid_request", "Attach a .pptx file in the 'file' field.")
    if not f.filename.lower().endswith((".pptx", ".potx")):
        return fail("unsupported_media_type", "Use a PowerPoint file (.pptx).", 415)
    from services import limits
    err = limits.storage_full_error()
    if err:
        return err
    if BrandTemplate.query.filter_by(user_id=g.user.id).count() >= MAX_TEMPLATES:
        return fail("too_many", f"You can keep {MAX_TEMPLATES} templates. Remove one first.", 409)
    try:
        found = brand.read_template(f.read(brand.MAX_BYTES + 1))
    except brand.TemplateError as e:
        return fail("invalid_file", str(e), 422)
    name = os.path.splitext(sanitize_filename(f.filename, fallback="template.pptx"))[0].replace("_", " ").strip()[:80] or "My template"
    data = {"tokens": found["tokens"], "fonts": found["fonts"]}
    if found["logo"]:
        blob, aspect = found["logo"]
        try:
            asset = _store_logo(blob, name)
            data["logo"] = {"url": f"/api/assets/{asset.id}/view", "aspect": aspect}
        except ValueError:
            pass  # not a picture we can draw: the template still works without its logo
    t = BrandTemplate(user_id=g.user.id, name=name, data=data)
    db.session.add(t)
    db.session.commit()
    return ok(_template_dict(t), 201)


def _store_logo(blob: bytes, name: str) -> VisualAsset:
    info = storage.validate_raster_image_bytes(blob)
    digest = hashlib.sha256(blob).hexdigest()
    asset = VisualAsset.query.filter_by(user_id=g.user.id, content_hash=digest).first()
    if asset:
        return asset
    filename = f"logo.{'png' if info['format'] == 'png' else 'jpg'}"
    key, provider = storage.save_asset_file(user_id=g.user.id, original_filename=filename, data=blob, content_type=info["mime_type"])
    asset = VisualAsset(user_id=g.user.id, filename=os.path.basename(key), original_filename=filename, file_type=info["format"], mime_type=info["mime_type"],
                        size_bytes=len(blob), content_hash=digest, storage_key=key, storage_provider=provider, width=info["width"], height=info["height"],
                        aspect_ratio=info["aspect_ratio"], title=f"{name} logo", tags=["logo"], visual_category="logo", is_company_logo=True)
    db.session.add(asset)
    db.session.flush()
    return asset


@bp.delete("/templates/mine/<tid>")
@require_auth
def delete_template(tid):
    """Decks made with the template keep their look: they hold a copy of its colours, fonts and logo."""
    t = BrandTemplate.query.filter_by(id=tid.removeprefix("brand:"), user_id=g.user.id).first()
    if not t:
        return fail("not_found", "Template not found.", 404)
    db.session.delete(t)
    db.session.commit()
    return ok({"deleted": True})
