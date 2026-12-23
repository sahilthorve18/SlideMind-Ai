"""Free research, sharper facts, variety and visible sources."""
import os
import types

import pytest

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from services import wiki_research as wiki
from services.deck import pipeline, validators
from services.deck.blocks import normalize_blocks
from services.deck.solver import build_scene


def F(i, claim, source="general", number=None, kind="fact"):
    return {"id": f"F{i}", "claim": claim, "source": source, "number": number, "kind": kind}


@pytest.fixture
def pages(monkeypatch):
    wiki._cache.clear()
    calls = []

    def get(url, params, headers, timeout):
        calls.append((url, params))
        if params.get("list") == "search":
            data = {"query": {"search": [{"title": "Volcano"}, {"title": "Mount Tambora"}]}}
        elif params["titles"] == "Volcano":
            data = {"query": {"pages": [{"title": "Volcano", "fullurl": "https://en.wikipedia.org/wiki/Volcano", "extract":
                    "A volcano is a rupture in the crust that lets lava escape from a magma chamber below the surface of a planet, over long periods.\n"
                    "== History ==\n" + "Unrelated filler sentence with no useful words at all in this whole paragraph here. " * 2 +
                    "\nThe volcano eruption of 1815 at Tambora killed 71,000 people and cooled the climate by 0.5 degrees in 1816 worldwide.\n"
                    "== See also ==\nA volcano list 1234 5678 that must never be used in any deck because it is only navigation text."}]}}
        else:
            data = {"query": {"pages": [{"title": "Mount Tambora", "missing": True}]}}
        return types.SimpleNamespace(json=lambda: data, raise_for_status=lambda: None, status_code=200, headers={})

    monkeypatch.setattr(wiki.requests, "get", get)
    return calls


def test_wikipedia_keeps_relevant_paragraphs_and_caches(pages):
    out = wiki.research([("en", "volcano eruption")], "how a volcano erupts")
    assert [p["url"] for p in out] == ["https://en.wikipedia.org/wiki/Volcano"]
    assert "71,000" in out[0]["text"] and "filler" not in out[0]["text"] and "navigation" not in out[0]["text"]
    n = len(pages)
    wiki.research([("en", "volcano eruption")], "how a volcano erupts")
    assert len(pages) == n


def test_wikipedia_waits_and_retries_when_refused(monkeypatch):
    waits, answers = [], [429, 429, 200]
    monkeypatch.setattr(wiki.time, "sleep", waits.append)
    monkeypatch.setattr(wiki.requests, "get", lambda *a, **k: types.SimpleNamespace(
        status_code=answers.pop(0), headers={"Retry-After": "2"}, json=lambda: {"ok": 1}, raise_for_status=lambda: None))
    assert wiki._paced_get("u", {}) == {"ok": 1}
    assert max(waits) == 3.0 and not answers


def test_wikipedia_host_cannot_be_chosen_from_outside(pages):
    assert wiki.research([("evil.com/", "x")], "x") == []
    assert pages == []
    assert wiki.lang_code("Hindi") == "hi" and wiki.lang_code("Klingon") == "en"


def test_article_facts_are_checked_against_their_own_page():
    passages = [{"id": "W1", "text": "It killed 71,000 people.", "url": "u"}, {"id": "W2", "text": "Nothing.", "url": "v"}]
    good, bad = F(1, "It killed 71,000 people", "W1"), F(2, "It killed 71,000 people", "W2")
    assert validators.filter_grounded_facts([good, bad], "", passages, "") == [good]


def test_empty_facts_are_dropped_but_never_all():
    solid = [F(i, f"Tambora fact {i} from 1815") for i in range(6)]
    meta = F(8, "The pitch is designed for an audience of business executives.")
    truism = F(9, "storytelling plays a crucial role in communication")
    assert validators.drop_empty_facts(solid + [meta, truism]) == solid
    assert validators.drop_empty_facts([truism]) == [truism]
    assert validators.drop_empty_facts([meta]) == [meta]


def _cards(n):
    return {"n": n, "kind": "content", "title": "t", "blocks": [{"type": "cards", "items": [{"title": "a", "body": "b"}, {"title": "c", "body": "d"}]}]}


def test_variety_asks_for_a_chart_and_fewer_cards():
    facts = [F(1, "12 in 2023", number="12"), F(2, "20 in 2024", number="20"), F(3, "x"), F(4, "born 1900", kind="date")]
    items = [{"n": n, "fact_ids": ids} for n, ids in ((2, ["F1", "F2"]), (3, ["F3"]), (4, ["F4"]), (5, ["F3"]))]
    out = validators.variety_problems({n: _cards(n) for n in (2, 3, 4, 5)}, items, facts)
    assert "chart" in out[2][0] and 3 not in out and "timeline" in out[4][0] and 5 in out


def test_failed_redesign_keeps_the_first_valid_version(monkeypatch):
    facts = [F(i, f"Lava fact {i} from Tambora in 1815", number=None) for i in range(1, 6)]
    items = [{"n": n, "role": "content", "message": "Lava moves in several ways", "fact_ids": ["F1"], "shape": "cards"} for n in (1, 2, 3)]

    def spec(n):
        return {"n": n, "kind": "content", "title": "Lava from Tambora moved fast", "blocks": [
            {"type": "cards", "items": [{"title": "Lava", "body": "Lava from Tambora"}, {"title": "Ash", "body": "Ash from Tambora"}]}]}

    def fake(prompt, *a, **k):
        if "FIX THESE PROBLEMS" in prompt:
            return {"slides": [{"n": n, "kind": "content", "title": "Bad 999 title here", "blocks": []} for n in (1, 2, 3)]}
        return {"slides": [spec(n) for n in (1, 2, 3)]}

    monkeypatch.setattr(pipeline, "_json", fake)
    params = {"topic": "Tambora lava", "audience": "beginners", "language": "English"}
    specs, warnings = pipeline.build_specs(params, facts, {"deck_title": "T", "archetype": "explain", "slides": items}, lambda *a: None)
    assert all(specs[n]["blocks"][0]["type"] == "cards" for n in (1, 2, 3))
    assert not any("simplified" in w for w in warnings)


def _chart(title, values):
    return {"kind": "content", "title": "Payments kept growing every year", "blocks": [
        {"type": "chart", "kind": "bar", "title": title, "labels": ["2021", "2025"], "series": [{"name": "", "values": values}]}]}


def test_chart_values_count_in_the_unit_the_chart_names():
    facts = [F(1, "In 2021 the value was 41 trillion rupees"), F(2, "In 2025 the value was 8.27 trillion rupees")]
    assert not validators.validate_slide(_chart("Value in trillion rupees", [41, 8.27]), facts, "")
    assert any("chart value 41" in e for e in validators.validate_slide(_chart("Value in rupees", [41, 8.27]), facts, ""))
    assert any("chart value 41" in e for e in validators.validate_slide(_chart("Value in billion rupees", [41, 8.27]), facts, ""))
    assert any("chart value 42" in e for e in validators.validate_slide(_chart("Value in trillion rupees", [42, 8.27]), facts, ""))


def test_big_numbers_keep_their_unit():
    def value(v):
        return normalize_blocks([{"type": "stat", "value": v, "label": "Losses"}])[0]["value"]
    assert value("USD 8 to 15 billion") == "$8–15B"
    assert value("250 billion") == "250 billion"
    assert value("1,500 trillion") == "1,500T"
    facts = [F(1, "Losses reach USD 8 to 15 billion a year")]
    spec = {"kind": "content", "title": "Losses are large every year", "blocks": [{"type": "stat", "value": "USD 8 to 15 billion", "label": "Losses"}]}
    assert not [e for e in validators.validate_slide(spec, facts, "") if "numbers" in e]


def test_sources_render_and_footer_credit():
    block = normalize_blocks([{"type": "sources", "items": [{"title": "Wikipedia: Volcano", "url": "https://en.wikipedia.org/wiki/Volcano"}]}])
    texts = [i["text"] for i in build_scene({"title": "Sources", "blocks": block}, "swiss_minimal")["items"] if i["k"] == "text"]
    assert "https://en.wikipedia.org/wiki/Volcano" in texts
    note = pipeline.source_note(["Wikipedia: Volcano"])
    texts = [i["text"] for i in build_scene({"title": "A title here now", "source_note": note, "blocks": [{"type": "callout", "text": "x"}]},
                                            "swiss_minimal", deck_title="Deck")["items"] if i["k"] == "text"]
    assert note in texts and "Deck" not in texts
