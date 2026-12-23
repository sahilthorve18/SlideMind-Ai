"""Image supply and selection, layout fit, PDF overlay transparency, and retired templates."""
import io
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from services.deck import image_search as vi
from services.deck import solver, visuals
from services.design_systems import DESIGN_SYSTEMS, resolve_theme_id


def _jpeg(w=800, h=600, color=(40, 90, 160)):
    out = io.BytesIO()
    Image.new("RGB", (w, h), color).save(out, "JPEG")
    return out.getvalue()


def _cand(i, source="Wikimedia Commons", title=None):
    return vi.CandidateImage(f"id{i}", title or f"Photo {i}", f"https://img.example/{i}.jpg", f"https://img.example/t{i}.jpg",
                             source, "page", "Artist", None, "CC", None, 1280, 720, 1.78, "d")


# ------------------------------------------------------------------ search
def test_wikimedia_thumbnails_use_only_widths_the_server_accepts():
    url = "https://thumb.wikimedia.org/wikipedia/commons/thumb/c/cc/Solar.jpg/60px-Solar.jpg?utm_source=x"
    for want in (640, 500, 1280, 100):
        out = vi.wikimedia_thumb(url, want)
        width = int(out.rsplit("/", 1)[-1].split("px-")[0])
        assert width in vi.WIKIMEDIA_THUMB_WIDTHS
        assert "?" not in out
    assert "/1280px-" in vi.wikimedia_thumb(url, 1280)


@patch("requests.get")
def test_wikipedia_candidates_get_downloadable_thumbnail(mock_get):
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"pages": [{"id": 1, "title": "Solar farm", "key": "Solar_farm",
                                         "thumbnail": {"url": "//thumb.wikimedia.org/x/thumb/a/ab/Farm.jpg/60px-Farm.jpg"}},
                                        {"id": 2, "title": "Flagland", "thumbnail": {"url": "//thumb.wikimedia.org/x/thumb/a/ab/Flag_of_X.svg/60px-Flag_of_X.svg.png"}}]}
    mock_get.return_value = resp
    out = vi.search_wikipedia_images("solar farm")
    assert [c.title for c in out] == ["Solar farm"]           # flags / svg are dropped
    assert "/500px-" in out[0].thumb_url and "/1280px-" in out[0].image_url
    assert "/640px-" not in out[0].thumb_url                  # 640 is rejected by Wikimedia with HTTP 400


@patch("time.sleep", lambda *_: None)
@patch("requests.get")
def test_commons_busy_error_is_not_mistaken_for_no_results(mock_get, monkeypatch, caplog):
    monkeypatch.setattr(vi, "_COMMONS_PAUSED_UNTIL", [0.0])
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"error": {"code": "cirrussearch-too-busy-error"}}
    mock_get.return_value = resp
    with caplog.at_level("WARNING"):
        assert vi.search_wikimedia_commons("solar farm") == []
    assert "cirrussearch-too-busy-error" in caplog.text
    assert mock_get.call_count == 2                           # one retry
    assert vi.search_wikimedia_commons("another query") == [] # paused: no further calls for a while
    assert mock_get.call_count == 2


def test_stock_photo_providers_are_asked_before_encyclopedic_ones(monkeypatch):
    order = []
    monkeypatch.setattr(vi, "search_pexels", lambda q, limit=6: order.append("pexels") or [_cand(1, "Pexels")])
    monkeypatch.setattr(vi, "search_unsplash", lambda q, limit=6: order.append("unsplash") or [_cand(2, "Unsplash")])
    monkeypatch.setattr(vi, "search_wikipedia_images", lambda q, limit=4: order.append("wikipedia") or [_cand(3)])
    monkeypatch.setattr(vi, "search_wikimedia_commons", lambda q, limit=6: order.append("commons") or [_cand(4)])
    brief = vi.VisualBrief(slide_title="t", main_message="t", key_concepts=["a"], search_keywords=["team meeting"])
    cands = vi.retrieve_image_candidates(brief, already_used_urls={"https://img.example/3.jpg"})
    assert order[:2] == ["pexels", "unsplash"]
    assert [c.source for c in cands][:2] == ["Pexels", "Unsplash"]
    assert all(c.image_url != "https://img.example/3.jpg" for c in cands)   # already-used pictures are never offered again


def test_search_phrases_are_short_noun_phrases_not_sentences():
    phrases = visuals.search_phrases("Customer churn fell after onboarding was shortened to three steps", "", "SaaS growth strategy")
    assert phrases and all(len(p.split()) <= 6 for p in phrases)
    assert "SaaS growth strategy" in phrases
    assert "Bengal Tiger" in visuals.search_phrases("Saving the Bengal Tiger", "", "")
    assert visuals.search_phrases("Slide title", "a bengal tiger", "Wildlife")[0] == "a bengal tiger"


# ------------------------------------------------------------------ selection
def _wire_pick(monkeypatch, cands, scores, full_ok=True):
    monkeypatch.setattr(vi, "retrieve_image_candidates", lambda *a, **k: list(cands))
    monkeypatch.setattr(visuals, "_thumb_jpeg", lambda *a, **k: _jpeg())
    seen = {}

    def fake_judge(thumbs, message, topic, subject="", captions=None):
        seen.update(n=len(thumbs), subject=subject, captions=captions)
        if isinstance(scores, Exception):
            raise scores
        return [{"score": s, "reason": "r"} for s in scores[:len(thumbs)]]

    monkeypatch.setattr(visuals, "judge_batch", fake_judge)
    from services import storage
    monkeypatch.setattr(storage, "get_or_cache_remote_image", lambda url, timeout=20: (_jpeg() if full_ok else None))
    return seen


def test_pick_image_takes_the_best_candidate_not_the_first_acceptable_one(monkeypatch):
    seen = _wire_pick(monkeypatch, [_cand(1), _cand(2), _cand(3)], [72, 95, 80])
    used = set()
    img = visuals.pick_image("Tigers keep forests in balance", "bengal tiger", "Wildlife", used, None, subject="a bengal tiger")
    assert img["url"] == "https://img.example/2.jpg" and img["relevance_score"] == 95
    assert seen["n"] == 3 and seen["subject"] == "a bengal tiger" and seen["captions"] == ["Photo 1", "Photo 2", "Photo 3"]
    assert "https://img.example/2.jpg" in used


def test_pick_image_reports_why_nothing_was_chosen(monkeypatch):
    diag = {}
    _wire_pick(monkeypatch, [_cand(1), _cand(2)], [30, 55])
    assert visuals.pick_image("msg", "q", "topic", set(), None, diag=diag) is None
    assert diag["reason"] == "no candidate was relevant enough" and diag["best_score"] == 55

    diag = {}
    _wire_pick(monkeypatch, [_cand(1)], RuntimeError("429"))
    assert visuals.pick_image("msg", "q", "topic", set(), None, diag=diag) is None
    assert "relevance check unavailable" in diag["reason"]     # the gate failing never lets an unchecked picture through

    diag = {}
    _wire_pick(monkeypatch, [], [])
    assert visuals.pick_image("msg", "q", "topic", set(), None, diag=diag) is None
    assert diag["reason"] == "image search returned nothing"


def test_pick_image_skips_a_winner_whose_full_file_will_not_download(monkeypatch):
    _wire_pick(monkeypatch, [_cand(1)], [90], full_ok=False)
    assert visuals.pick_image("msg", "q", "topic", set(), None) is None


def test_thumbnail_rejects_tiny_and_banner_shaped_pictures(monkeypatch):
    from services import storage
    for size, ok in (((800, 600), True), ((120, 90), False), ((2000, 300), False)):
        monkeypatch.setattr(storage, "get_or_cache_remote_image", lambda url, timeout=8, _s=size: _jpeg(*_s))
        assert (visuals._thumb_jpeg("https://img.example/a.jpg") is not None) is ok


# ------------------------------------------------------------------ layout
THEMES_SHOWN = ("editorial_luxury", "bold_dark_tech", "vibrant_retro_modern", "linear_dark", "apple_keynote", "editorial_monocle",
                "stripe_scale", "swiss_bauhaus", "pitch_venture", "luxury_maison", "nordic_frost", "california_warmth")
STATS = {"type": "stat_row", "items": [{"value": "90 GW", "label": "Installed solar", "note": "Sample figure"},
                                       {"value": "48%", "label": "Share of new additions"},
                                       {"value": "2030", "label": "Target year for 500 GW"}]}
CHART = {"type": "chart", "kind": "bar", "title": "Capacity added per year, GW", "labels": ["2020", "2021", "2022", "2023"],
         "series": [{"name": "Solar", "values": [4, 10, 13, 24]}, {"name": "Wind", "values": [1, 2, 2, 4]}]}


def _inside(inner, outer, tol=0.02):
    return (inner["x"] >= outer["x"] - tol and inner["y"] >= outer["y"] - tol
            and inner["x"] + inner["w"] <= outer["x"] + outer["w"] + tol and inner["y"] + inner["h"] <= outer["y"] + outer["h"] + tol)


@pytest.mark.parametrize("theme", THEMES_SHOWN)
def test_stats_beside_chart_keep_the_chart_large_and_text_inside_cards(theme):
    sc = solver.build_scene({"kind": "content", "title": "Capacity is growing, but the mix is still coal-heavy", "kicker": "Scale",
                             "blocks": [STATS, CHART]}, theme, 2, 6, "Deck")
    chart = next(p for p in sc["items"] if p["k"] == "chart")
    assert chart["h"] >= 2.6 and chart["w"] >= 4.0, f"chart squeezed to {chart['w']:.1f}x{chart['h']:.1f}in"
    values = [p for p in sc["items"] if p["k"] == "text" and p["text"] in ("90 GW", "48%", "2030")]
    assert len(values) == 3 and len({p["size"] for p in values}) == 1      # numbers read as one set, none wrapped smaller
    for txt in ("90 GW", "Target year for 500 GW", "Installed solar"):
        t = next(p for p in sc["items"] if p["k"] == "text" and p["text"].startswith(txt[:12]))
        cards = [p for p in sc["items"] if p["k"] in ("rect", "line") and p.get("g") == t["g"] and p["k"] == "rect" and p["w"] < 6]
        if cards:   # underline-style themes draw a rule instead of a box
            assert any(_inside(t, cd) for cd in cards), f"'{txt}' overflows its card in {theme}"


@pytest.mark.parametrize("theme", THEMES_SHOWN)
def test_photo_never_covers_the_slide_title(theme):
    img = {"url": "https://img.example/a.jpg"}
    for idx in (1, 2):   # odd and even slides (mirrored layouts)
        sc = solver.build_scene({"kind": "content", "title": "Three forces drove the price collapse", "image": img,
                                 "blocks": [{"type": "cards", "items": [{"title": "A", "body": "b"}, {"title": "B", "body": "b"}]}]},
                                theme, idx, 6, "Deck")
        pic = next(p for p in sc["items"] if p["k"] == "image")
        title = next(p for p in sc["items"] if p["k"] == "text" and p["text"].startswith("Three forces"))
        overlap_x = min(pic["x"] + pic["w"], title["x"] + title["w"]) - max(pic["x"], title["x"])
        overlap_y = min(pic["y"] + pic["h"], title["y"] + title["h"]) - max(pic["y"], title["y"])
        assert not (overlap_x > 0.05 and overlap_y > 0.05), f"photo overlaps title in {theme} (slide {idx})"
        assert pic.get("fy") == 0.36


def test_chart_with_one_takeaway_puts_the_takeaway_beside_not_above():
    sc = solver.build_scene({"kind": "content", "title": "Solar tariffs fell below coal", "blocks": [
        {**CHART, "kind": "line"}, {"type": "callout", "label": "Takeaway", "text": "New solar undercuts new coal by roughly half."}]},
        "stripe_scale", 1, 6, "Deck")
    chart = next(p for p in sc["items"] if p["k"] == "chart")
    assert chart["h"] >= 3.0


def test_table_with_blank_corner_header_has_no_solid_block():
    sc = solver.build_scene({"kind": "content", "title": "Compare", "blocks": [
        {"type": "comparison_table", "headers": ["", "Utility", "Rooftop"], "rows": [["Cost", "Low", "High"], ["Land", "Large", "None"]]}]},
        "linear_dark", 1, 6, "Deck")
    hdr = next(p for p in sc["items"] if p["k"] == "text" and p["text"] == "Utility")
    left_of_hdr = [p for p in sc["items"] if p["k"] == "rect" and p.get("fill") and abs(p["y"] - hdr["y"]) < 0.01 and p["x"] + p["w"] <= hdr["x"]]
    assert not left_of_hdr


def test_pdf_overlay_stays_translucent_over_cover_photo(monkeypatch):
    """reportlab resets fill alpha inside setFillColor; the dark overlay used to hide the cover photo completely."""
    import fitz

    from services.deck import images, render_pdf
    monkeypatch.setattr(images, "image_bytes", lambda src, owner_user_id=None: _jpeg(1280, 720, (240, 240, 240)))
    sc = solver.build_scene({"kind": "title", "title": "T", "image": {"url": "https://img.example/a.jpg"}, "blocks": []}, "apple_keynote", 0, 3, "D")
    overlay = [p for p in sc["items"] if p["k"] == "rect" and 0 < p.get("alpha", 1) < 1]
    assert overlay
    px = fitz.open(stream=render_pdf.scenes_to_pdf([sc], "D"), filetype="pdf")[0].get_pixmap(matrix=fitz.Matrix(0.2, 0.2))
    r, g, b = px.pixel(4, 4)
    assert 60 < r < 200, f"corner pixel {r} should be the photo seen through the overlay, not opaque black"


# ------------------------------------------------------------------ templates
def test_retired_templates_resolve_to_a_kept_design():
    for old in ("brutalist_raw", "cyber_terminal", "tokyo_neon", "monochrome_monument"):
        assert old not in DESIGN_SYSTEMS
        assert resolve_theme_id(old) in THEMES_SHOWN
        solver.build_scene({"kind": "title", "title": "T", "blocks": []}, old, 0, 1, "D")   # old decks still render
    assert all(t in DESIGN_SYSTEMS for t in THEMES_SHOWN)
