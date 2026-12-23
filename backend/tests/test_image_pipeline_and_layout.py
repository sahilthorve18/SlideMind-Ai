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


# ------------------------------------------------------------------ generated-deck regressions
EV_CARDS = {"type": "cards", "items": [
    {"title": "Segment Diversity", "tag": "Segments", "body": "The Indian EV market includes various segments such as two-wheelers, three-wheelers, and four-wheelers."},
    {"title": "Two-Wheeler Adoption", "tag": "Market share", "body": "Electric two-wheelers currently account for the largest share of EV adoption in India."},
    {"title": "Three-Wheeler Growth", "tag": "Urban transit", "body": "Electric three-wheelers, including auto-rickshaws, have seen rapid electrification in Indian cities."}]}
EV_TITLE = "Two and three-wheelers lead current EV adoption due to lower operating costs"


def _overlaps(a, b, tol=0.03):
    return (min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) > tol
            and min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) > tol)


@pytest.mark.parametrize("theme", THEMES_SHOWN + ("modern_light",))
def test_cards_beside_a_photo_never_collide_or_lose_text(theme):
    for idx in (1, 2):
        sc = solver.build_scene({"kind": "content", "title": EV_TITLE, "kicker": "Market segments", "image": {"url": "https://img.example/a.jpg"},
                                 "blocks": [EV_CARDS]}, theme, idx, 7, "Deck")
        assert not sc["warnings"], f"{theme}: {sc['warnings']}"
        texts = [p for p in sc["items"] if p["k"] == "text"]
        assert not any("…" in p["text"] for p in texts)
        for it in EV_CARDS["items"]:
            title = next(p for p in texts if p["text"] == it["title"])
            body = next(p for p in texts if p["text"] == it["body"])
            assert not _overlaps(title, body), f"{theme}: '{it['title']}' runs into its body text"
            from services.deck import fit as F
            widest_word = max(F.text_width_in(wd, title["size"], True, False) for wd in it["title"].split())
            assert widest_word <= title["w"] + 0.25, f"{theme}: a word of '{it['title']}' is wider than its column"


def test_photo_sits_under_a_short_side_title_so_content_keeps_its_width():
    sc = solver.build_scene({"kind": "content", "title": "Three forces cut costs", "image": {"url": "https://img.example/a.jpg"},
                             "blocks": [EV_CARDS]}, "swiss_bauhaus", 1, 7, "Deck")
    pic = next(p for p in sc["items"] if p["k"] == "image")
    title = next(p for p in sc["items"] if p["k"] == "text" and p["text"] == "Three forces cut costs")
    assert pic["y"] > title["y"] + title["h"] - 0.05 and abs(pic["x"] - title["x"]) < 0.3
    body = next(p for p in sc["items"] if p["k"] == "text" and p["text"] == EV_CARDS["items"][0]["body"])
    assert body["size"] >= 14


def test_lone_callout_is_compact_not_a_slide_high_empty_box():
    sc = solver.build_scene({"kind": "content", "title": "High battery costs remain a barrier", "blocks": [
        {"type": "callout", "label": "Key challenge", "text": "High initial purchase costs, driven by battery prices, are a major barrier."}]},
        "stripe_scale", 3, 7, "Deck")
    box = max((p for p in sc["items"] if p["k"] == "rect" and p.get("g") == 1), key=lambda p: p["w"] * p["h"])
    assert box["h"] <= 2.8


def test_two_node_diagram_under_a_callout_keeps_its_text():
    spec = {"kind": "content", "title": "Long-term targets aim to transition a major share of new sales to electric", "blocks": [
        {"type": "callout", "label": "Long-term goal", "text": "The target for EV penetration in India involves transitioning a significant "
                                                                 "percentage of new vehicle sales to electric over the coming decade."},
        {"type": "diagram", "nodes": [{"id": "a", "label": "New Vehicle Sales", "detail": "Baseline sales across vehicle categories"},
                                      {"id": "b", "label": "Electric Vehicle Target", "detail": "Significant share of new sales converted to EV over coming decade"}],
         "edges": [{"from": "a", "to": "b", "label": "Decadal transition"}]}]}
    for theme in THEMES_SHOWN:
        sc = solver.build_scene(spec, theme, 6, 7, "Deck")
        assert not sc["warnings"], f"{theme}: {sc['warnings']}"
        label = next(p for p in sc["items"] if p["k"] == "text" and p["text"] == "Decadal transition")
        nodes = [p for p in sc["items"] if p["k"] == "rect" and p.get("g") == label["g"] and p["h"] > 0.6 and p["w"] > 1.5]
        assert not any(_overlaps(label, nd) for nd in nodes), f"{theme}: arrow label is hidden behind a node"


def test_slightly_long_text_is_kept_whole_and_long_text_ends_on_a_sentence():
    from services.deck.blocks import BUDGET, normalize_block
    body = ("The Faster Adoption and Manufacturing of Hybrid and Electric Vehicles (FAME) scheme was introduced by the Indian "
            "government to subsidise buyers.")
    assert BUDGET["step_body"] < len(body) <= int(BUDGET["step_body"] * 1.4)
    out = normalize_block({"type": "steps", "items": [{"title": "Introduce FAME", "body": body}, {"title": "State policies", "body": "Short."}]})
    assert out["items"][0]["body"] == body
    long = "First sentence about subsidies that is reasonably long and complete. " * 6
    cut = normalize_block({"type": "steps", "items": [{"title": "A", "body": long}, {"title": "B", "body": "x"}]})["items"][0]["body"]
    assert cut.endswith(".") and "…" not in cut and len(cut) <= int(BUDGET["step_body"] * 1.4)


def test_rate_limited_model_is_skipped_on_following_calls(monkeypatch):
    from app import create_app
    from services import gemini
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    monkeypatch.setattr(gemini, "_is_testing_mode", lambda: False)
    gemini.clear_model_404_cache()
    calls = []

    def call(model):
        calls.append(model)
        if model == "big":
            raise gemini.GeminiRateLimitError() from RuntimeError("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier limit: 20")
        return "ok"

    with app.app_context():
        assert gemini.call_with_model_fallback(call, ["big", "small"], "t") == "ok"
        assert gemini.call_with_model_fallback(call, ["big", "small"], "t") == "ok"
    gemini.clear_model_404_cache()
    assert calls == ["big", "small", "small"]          # the exhausted model is not tried again
    assert gemini._quota_pause_seconds(RuntimeError("quota ... PerDay ...")) >= 900
    assert gemini._quota_pause_seconds(RuntimeError("Please retry in 12.4s")) <= 60


def test_busy_model_is_retried_after_a_wait_instead_of_failing_the_job(monkeypatch):
    from app import create_app
    from services import gemini
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    monkeypatch.setattr(gemini, "_is_testing_mode", lambda: False)
    waits = []
    monkeypatch.setattr(gemini.time, "sleep", lambda s: waits.append(s))
    gemini.clear_model_404_cache()
    calls = []

    def call(model):
        calls.append(model)
        if model == "quota":
            raise gemini.GeminiRateLimitError() from RuntimeError("429 RESOURCE_EXHAUSTED quota")
        if calls.count("lite") < 3:
            raise gemini.GeminiError("x") from RuntimeError("503 UNAVAILABLE. This model is currently experiencing high demand.")
        return "ok"

    with app.app_context():
        assert gemini.call_with_model_fallback(call, ["lite", "quota"], "t") == "ok"
    gemini.clear_model_404_cache()
    assert calls == ["lite", "quota", "lite", "lite"] and waits == [10.0, 20.0]   # only the busy model is retried
    assert not gemini._is_busy_error(RuntimeError("429 RESOURCE_EXHAUSTED"))


@pytest.mark.parametrize("theme", THEMES_SHOWN + ("modern_light",))
def test_two_wide_blocks_with_a_photo_stay_on_the_slide_and_apart(theme):
    title = "The mid-19th century marked the historic launch of the first passenger trains."
    tl = {"type": "timeline", "items": [
        {"when": "April 16, 1853", "title": "First Passenger Train", "body": "Ran between Bombay and Thane, operated by the Great Indian Peninsula Railway."},
        {"when": "1854", "title": "Eastern India Launch", "body": "The East Indian Railway Company introduced the first train from Howrah to Hooghly."}]}
    st = {"type": "stat_row", "items": [{"value": "34", "label": "Kilometers covered"}, {"value": "3", "label": "Locomotives"}]}
    steps = {"type": "steps", "items": [
        {"title": "Amalgamation", "body": "Numerous fragmented railway systems were amalgamated into a single, unified nationalized entity."},
        {"title": "Formal Nationalization", "body": "Indian Railways was formally nationalized in 1951, reorganizing into distinct geographical zones."},
        {"title": "Manufacturing Self-Sufficiency", "body": "The Chittaranjan Locomotive Works and Integral Coach Factory were established to achieve "
                                                             "manufacturing self-sufficiency."}]}
    for blocks, img in (([tl, st], {"url": "https://img.example/a.jpg"}), ([steps, st], None)):
        for idx in (1, 2):
            sc = solver.build_scene({"kind": "content", "title": title, "kicker": "Early operations", "image": img, "blocks": blocks}, theme, idx, 6, "D")
            assert not sc["warnings"], f"{theme}: {sc['warnings']}"
            texts = [p for p in sc["items"] if p["k"] == "text"]
            assert all(p["y"] >= 0.2 and p["y"] + p["h"] <= solver.H - 0.2 for p in texts if p.get("g")), f"{theme}: text runs off the slide"
            pic = next((p for p in sc["items"] if p["k"] == "image"), None)
            if pic:
                hit = [p["text"][:30] for p in texts if p.get("g") in (1, 2) and _overlaps(p, pic)]
                assert not hit, f"{theme}: photo covers {hit}"
            body = [p for p in texts if p["text"].startswith(("Numerous fragmented", "Ran between"))]
            assert all(p["w"] >= 1.7 for p in body), f"{theme}: body column only {body[0]['w']:.1f}in wide"
