"""Slide model rows -> spec -> scene. Handles new composed slides and converts older saved slides (bullets,
cards, kpis, process_steps...) into blocks so every deck renders through the same engine."""
import copy
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .blocks import normalize_blocks
from .solver import build_scene
from .tokens import Theme, theme_of

SECTION_LAYOUTS = {"section_header", "section_divider", "section_divider_monument"}


def _asset_owner_allows_refresh(asset_id: str, owner_user_id: str | None) -> bool:
    """Return True if asset_id may be signed for owner_user_id.

    When a VisualAsset record exists in DB, only the asset's actual owner matches.
    Never mint a deck owner's signature for an asset owned by a different user.
    """
    if not owner_user_id:
        return False
    try:
        from flask import has_app_context
        if has_app_context():
            from models import VisualAsset
            asset = VisualAsset.query.filter_by(id=asset_id).first()
            if asset is not None and asset.user_id != owner_user_id:
                return False
    except Exception:
        return False
    return True


def refresh_asset_url_for_preview(url: str, owner_user_id: str | None) -> str:
    """Replace the query token on a local /api/assets/<id>/... URL with a fresh preview token.

    Preserves the URL's existing scheme/host/path base and any non-token query params.
    If the referenced asset is owned by another user (or no owner_user_id is available),
    strips any token parameter rather than minting a valid signature for the deck owner.
    """
    if not isinstance(url, str) or "/api/assets/" not in url:
        return url
    from services.prompt_safety import extract_asset_id_from_url

    asset_id = extract_asset_id_from_url(url)
    if not asset_id:
        return url

    parts = urlsplit(url)
    kept_query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != "token"]
    from services import storage
    if _asset_owner_allows_refresh(asset_id, owner_user_id):
        token = storage.generate_signed_asset_token(
            asset_id,
            owner_user_id,
            expires_in_seconds=storage.ASSET_URL_TTL_SECONDS,
        )
        kept_query.append(("token", token))
    rebuilt = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept_query), parts.fragment))
    return storage.absolute_asset_url(rebuilt)


def _refresh_image_ref(val, owner_user_id: str | None):
    if isinstance(val, str):
        return refresh_asset_url_for_preview(val, owner_user_id)
    if isinstance(val, dict):
        out = dict(val)
        if isinstance(out.get("url"), str):
            out["url"] = refresh_asset_url_for_preview(out["url"], owner_user_id)
        if isinstance(out.get("image_url"), str):
            out["image_url"] = refresh_asset_url_for_preview(out["image_url"], owner_user_id)
        return out
    return val


def refresh_content_asset_urls(content: dict | None, owner_user_id: str | None) -> dict | None:
    """Return a deep copy of slide content with fresh preview tokens on local asset URLs."""
    if not isinstance(content, dict):
        return content
    out = copy.deepcopy(content)
    if out.get("image") is not None:
        out["image"] = _refresh_image_ref(out["image"], owner_user_id)
    if out.get("original_image") is not None:
        out["original_image"] = _refresh_image_ref(out["original_image"], owner_user_id)
    if isinstance(out.get("masked_images"), dict):
        out["masked_images"] = {k: _refresh_image_ref(v, owner_user_id) for k, v in out["masked_images"].items()}
    if isinstance(out.get("spec"), dict):
        if out["spec"].get("image") is not None:
            out["spec"]["image"] = _refresh_image_ref(out["spec"]["image"], owner_user_id)
        if out["spec"].get("original_image") is not None:
            out["spec"]["original_image"] = _refresh_image_ref(out["spec"]["original_image"], owner_user_id)
        if isinstance(out["spec"].get("blocks"), list):
            for b in out["spec"]["blocks"]:
                if isinstance(b, dict) and b.get("type") == "image" and b.get("src") is not None:
                    b["src"] = _refresh_image_ref(b["src"], owner_user_id)
    return out


def legacy_blocks(content: dict) -> list[dict]:
    blocks = []
    kpis = [k for k in (content.get("kpis") or []) if isinstance(k, dict)]
    if len(kpis) >= 2:
        blocks.append({"type": "stat_row", "items": [{"value": k.get("value"), "label": k.get("label"), "note": k.get("description") or k.get("delta")}
                                                    for k in kpis]})
    steps = content.get("process_steps") or []
    if len(steps) >= 2:
        blocks.append({"type": "steps", "items": [{"title": s.get("title"), "body": s.get("description")} for s in steps if isinstance(s, dict)]})
    cards = content.get("cards") or []
    if len(cards) >= 2:
        blocks.append({"type": "cards", "items": [{"title": c.get("title"), "body": c.get("body"), "tag": c.get("badge")} for c in cards if isinstance(c, dict)]})
    tbl = content.get("table")
    if isinstance(tbl, dict) and tbl.get("headers") and tbl.get("rows"):
        blocks.append({"type": "comparison_table", "headers": tbl["headers"], "rows": tbl["rows"]})
    ch = content.get("chart")
    if isinstance(ch, dict) and ch.get("labels") and ch.get("values"):
        blocks.append({"type": "chart", "kind": ch.get("type", "bar"), "labels": ch["labels"], "series": [{"name": "", "values": ch["values"]}],
                       "title": ch.get("title", "")})
    bl = [b["text"] if isinstance(b, dict) else str(b) for b in (content.get("bullets") or [])]
    if bl and not blocks:
        blocks.append({"type": "bullets", "items": bl})
    elif bl and len(blocks) == 1 and blocks[0]["type"] in ("chart",):
        blocks.append({"type": "bullets", "items": bl[:3]})
    return blocks


def slide_spec(slide, idx: int, total: int, owner_user_id: str | None = None) -> dict:
    owner_id = owner_user_id or getattr(getattr(slide, "presentation", None), "user_id", None)
    content = slide.content or {}
    spec = content.get("spec")
    img = content.get("image") if isinstance(content.get("image"), dict) and content["image"].get("url") else None
    if isinstance(spec, dict) and spec.get("blocks") is not None or (isinstance(spec, dict) and spec.get("kind") in ("title", "section")):
        out = copy.deepcopy(spec)
    else:
        layout = content.get("layout", "")
        kind = "title" if idx == 0 else ("section" if layout in SECTION_LAYOUTS else "content")
        out = {"kind": kind, "blocks": legacy_blocks(content), "tagline": content.get("tagline", "")}
    out["title"] = slide.title or out.get("title") or ""
    chosen_img = img if out.get("visual_plan", "photo" if img else "none") == "photo" or img else None
    out["image"] = _refresh_image_ref(chosen_img, owner_id) if chosen_img is not None else None
    if isinstance(out.get("blocks"), list):
        for b in out["blocks"]:
            if isinstance(b, dict) and b.get("type") == "image" and b.get("src") is not None:
                b["src"] = _refresh_image_ref(b["src"], owner_id)
    out["notes"] = slide.speaker_notes or ""
    # `purpose` is an internal planning note: it is never rendered.
    out.pop("purpose", None)
    return out


def deck_theme(presentation):
    """The deck's style for build_scene, with a working address for the template's logo."""
    theme = theme_of(presentation.settings)
    if isinstance(theme, Theme) and theme.logo:
        theme.logo = {**theme.logo, "url": refresh_asset_url_for_preview(theme.logo["url"], getattr(presentation, "user_id", None))}
    return theme


def build_scenes(presentation) -> list[dict]:
    theme = deck_theme(presentation)
    owner_id = getattr(presentation, "user_id", None)
    slides = sorted(presentation.slides, key=lambda s: s.position)
    return [build_scene(slide_spec(s, i, len(slides), owner_user_id=owner_id), theme, i, len(slides), presentation.title or "") for i, s in enumerate(slides)]


def to_4_3(scenes: list[dict]) -> list[dict]:
    """The same slides on a 4:3 page: as wide as before and 10" tall, so text keeps its size. Content sits in the middle;
    backgrounds, bands and photos that reach the top or bottom edge are stretched to reach the new one."""
    old, new = 7.5, 10.0
    pad, eps = (new - old) / 2, 0.02
    out = []
    for sc in scenes:
        items = []
        for p in sc["items"]:
            p = dict(p)
            if p["k"] == "line":
                ys = [p["y1"], p["y2"]]
                vertical = abs(p["x1"] - p["x2"]) < eps
                for key in ("y1", "y2"):
                    y = p[key]
                    top, bottom = vertical and y == min(ys) and y <= eps, vertical and y == max(ys) and y >= old - eps
                    p[key] = y if top else y + 2 * pad if bottom else y + pad
            else:
                top, bottom = p["y"] <= eps, p["y"] + p["h"] >= old - eps
                if p["k"] in ("rect", "image") and p.get("fit") != "contain":
                    p["h"] += pad * (top + bottom)
                    p["y"] += 0 if top else pad
                elif p["k"] == "ellipse" and top != bottom:  # a decoration cut off by the edge stays on that edge
                    p["y"] += 0 if top else 2 * pad
                else:
                    p["y"] += pad
            items.append(p)
        out.append({**sc, "items": items, "h": new})
    return out


def plain_bullets(spec: dict) -> list[str]:
    """Flat text lines of a spec's blocks, for the audit, Google Slides publishing and search."""
    out = []
    for b in normalize_blocks(spec.get("blocks")):
        t = b["type"]
        if t in ("cards", "steps"):
            out += [f"{i['title']}: {i['body']}" if i.get("body") else i["title"] for i in b["items"]]
        elif t == "bullets":
            out += b["items"]
        elif t == "stat_row":
            out += [f"{i['value']} {i['label']}" for i in b["items"]]
        elif t == "timeline":
            out += [f"{i['when']} {i['title']}".strip() for i in b["items"]]
        elif t == "diagram":
            out += [n["label"] + (f": {n['detail']}" if n["detail"] else "") for n in b["nodes"]]
        elif t == "comparison_table":
            out += [" | ".join(r) for r in b["rows"]]
        elif t == "before_after":
            out += [f"{b[k]['title']}: " + "; ".join(b[k]["points"]) for k in ("before", "after")]
        elif t == "sources":
            out += [f"{i['title']} {i['url']}".strip() for i in b["items"]]
        elif t in ("callout", "quote", "headline"):
            out.append(b["text"])
        elif t == "chart":
            out.append((b["title"] or "Chart") + ": " + ", ".join(f"{l} {v:g}" for l, v in zip(b["labels"], b["series"][0]["values"])))
        elif t == "matrix_2x2":
            out += [q["title"] for q in b["quadrants"]]
    return [re.sub(r"\s+", " ", x).strip() for x in out if x]
