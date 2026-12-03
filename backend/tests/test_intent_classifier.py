import pytest
from services.intent_classifier import (
    INTENT_NORMAL_CHAT,
    INTENT_CREATE_PRESENTATION,
    INTENT_EDIT_PRESENTATION,
    INTENT_AMBIGUOUS,
    classify_chat_intent,
)


def test_normal_chat_intents():
    normal_prompts = [
        "Hi",
        "Hello",
        "How are you?",
        "What can you do?",
        "Explain artificial intelligence.",
        "Tell me about Python.",
        "Thank you.",
        "who are you",
        "good morning",
        "thanks so much!",
    ]
    for prompt in normal_prompts:
        # Test with and without active presentation
        res_no_pres = classify_chat_intent(prompt, has_active_presentation=False)
        assert res_no_pres.intent == INTENT_NORMAL_CHAT, f"Expected normal_chat for '{prompt}', got {res_no_pres.intent}"

        res_with_pres = classify_chat_intent(prompt, has_active_presentation=True, active_title="AI Deck")
        assert res_with_pres.intent == INTENT_NORMAL_CHAT, f"Expected normal_chat for '{prompt}' with active presentation, got {res_with_pres.intent}"


def test_presentation_explanation_is_normal_chat():
    explanation_prompts = [
        "Explain my presentation",
        "Explain this presentation",
        "Summarize my presentation",
        "Summarize this deck",
        "What is this presentation about?",
        "What is on slide 2?",
        "Tell me about slide 3",
        "Can you describe the slides?",
    ]
    for prompt in explanation_prompts:
        res = classify_chat_intent(prompt, has_active_presentation=True, active_title="My Sales Pitch")
        assert res.intent == INTENT_NORMAL_CHAT, f"Expected normal_chat for '{prompt}', got {res.intent}"


def test_create_presentation_intents():
    creation_prompts = [
        ("Create a 10-slide presentation about artificial intelligence.", "artificial intelligence", 10),
        ("Make a PowerPoint about climate change.", "climate change", 6),
        ("Generate a presentation on cybersecurity.", "cybersecurity", 6),
        ("Build a pitch deck for a startup", "pitch deck for a startup", 6),
    ]
    for prompt, expected_topic_substr, expected_slides in creation_prompts:
        res = classify_chat_intent(prompt, has_active_presentation=False)
        assert res.intent == INTENT_CREATE_PRESENTATION, f"Expected create_presentation for '{prompt}', got {res.intent}"
        assert res.slide_count == expected_slides
        assert expected_topic_substr.lower() in res.topic.lower()


def test_edit_presentation_intents():
    edit_prompts = [
        "Change slide 3's title.",
        "Add a conclusion slide.",
        "Make the presentation more professional.",
        "Replace the image on slide 2.",
        "Change the theme of this presentation.",
        "Delete slide 4",
        "Shorten the bullet points on slide 1",
    ]
    for prompt in edit_prompts:
        # When active presentation exists:
        res = classify_chat_intent(prompt, has_active_presentation=True, active_title="Existing Deck")
        assert res.intent == INTENT_EDIT_PRESENTATION, f"Expected edit_presentation for '{prompt}', got {res.intent}"

        # When NO active presentation exists:
        res_no_pres = classify_chat_intent(prompt, has_active_presentation=False)
        assert res_no_pres.intent != INTENT_EDIT_PRESENTATION, f"Should not trigger edit when no presentation is active: '{prompt}'"


def test_ambiguous_intents():
    ambiguous_prompts = [
        "Slide 3 is too crowded and wordy.",
        "The presentation is too technical.",
    ]
    for prompt in ambiguous_prompts:
        res = classify_chat_intent(prompt, has_active_presentation=True, active_title="Tech Deck")
        assert res.intent in (INTENT_AMBIGUOUS, INTENT_NORMAL_CHAT)
        if res.intent == INTENT_AMBIGUOUS:
            assert res.clarification


@pytest.mark.parametrize(
    ("text", "active_expected", "no_deck_expected"),
    [
        ("make a presentation on climate change", INTENT_CREATE_PRESENTATION, INTENT_CREATE_PRESENTATION),
        ("create a 10 slide deck on solar energy", INTENT_CREATE_PRESENTATION, INTENT_CREATE_PRESENTATION),
        ("generate slides about the history of jazz", INTENT_CREATE_PRESENTATION, INTENT_CREATE_PRESENTATION),
        ("make slide 3 shorter", INTENT_EDIT_PRESENTATION, INTENT_AMBIGUOUS),
        ("make the deck more visual", INTENT_EDIT_PRESENTATION, INTENT_AMBIGUOUS),
        ("add a pricing slide", INTENT_EDIT_PRESENTATION, INTENT_AMBIGUOUS),
        ("convert this deck to Hindi", INTENT_EDIT_PRESENTATION, INTENT_AMBIGUOUS),
        ("change the theme to dark", INTENT_EDIT_PRESENTATION, INTENT_AMBIGUOUS),
        ("Can you include examples of startups?", INTENT_EDIT_PRESENTATION, INTENT_NORMAL_CHAT),
        ("Explain how to add data to a chart in Excel", INTENT_NORMAL_CHAT, INTENT_NORMAL_CHAT),
        ("How do I make it more engaging when presenting?", INTENT_NORMAL_CHAT, INTENT_NORMAL_CHAT),
        ("What is the best way to turn data into insights?", INTENT_NORMAL_CHAT, INTENT_NORMAL_CHAT),
        ("tell me about the history of text messaging", INTENT_NORMAL_CHAT, INTENT_NORMAL_CHAT),
        ("what is a good tone for investors?", INTENT_NORMAL_CHAT, INTENT_NORMAL_CHAT),
        ("write an email to my professor about the presentation", INTENT_NORMAL_CHAT, INTENT_NORMAL_CHAT),
    ],
)
def test_intent_classifier_decision_table(text, active_expected, no_deck_expected):
    from services.intent_classifier import classify_by_rules

    res_active = classify_by_rules(text, has_active_presentation=True)
    assert res_active is not None, f"classify_by_rules returned None (active deck) for {text!r}"
    assert res_active.intent == active_expected, (
        f"Active deck mismatch for {text!r}: expected {active_expected}, got {res_active.intent}"
    )

    res_no_deck = classify_by_rules(text, has_active_presentation=False)
    assert res_no_deck is not None, f"classify_by_rules returned None (no deck) for {text!r}"
    assert res_no_deck.intent == no_deck_expected, (
        f"No-deck mismatch for {text!r}: expected {no_deck_expected}, got {res_no_deck.intent}"
    )
    if no_deck_expected == INTENT_AMBIGUOUS:
        assert "no active presentation" in res_no_deck.clarification.lower() or "active presentation" in res_no_deck.clarification.lower()


def test_widened_natural_edit_phrases_route_to_edit():
    from services.intent_classifier import classify_by_rules

    natural_edits = [
        "put a quote on slide 2",
        "use dark theme",
        "switch to startup pitch theme",
        "redo slide 3",
        "change the colors",
        "focus slide 2 on pricing",
        "rename slide 1 to Welcome",
        "trim the bullet points",
    ]
    for prompt in natural_edits:
        res = classify_by_rules(prompt, has_active_presentation=True)
        assert res is not None and res.intent == INTENT_EDIT_PRESENTATION, (
            f"Expected edit_presentation for {prompt!r}, got {res}"
        )


def test_singular_slide_translation_and_mode_edits():
    from services.intent_classifier import classify_by_rules

    slide_and_lang_edits = [
        "make a pricing slide",
        "create a slide about unit economics",
        "generate another slide for timeline",
        "translate to Hindi",
        "use dark mode",
        "fix the spelling errors",
    ]
    for prompt in slide_and_lang_edits:
        res_active = classify_by_rules(prompt, has_active_presentation=True)
        assert res_active is not None and res_active.intent == INTENT_EDIT_PRESENTATION, (
            f"Expected edit_presentation (active) for {prompt!r}, got {res_active}"
        )

    # Singular slide creation with NO active presentation must clarify "no active presentation", never create a full new deck
    for prompt in ("make a pricing slide", "create a slide about unit economics"):
        res_none = classify_by_rules(prompt, has_active_presentation=False)
        assert res_none is not None and res_none.intent == INTENT_AMBIGUOUS, (
            f"Expected ambiguous (no deck) for {prompt!r}, got {res_none}"
        )
