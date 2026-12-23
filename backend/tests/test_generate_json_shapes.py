"""Models sometimes return the list we asked for without the object around it."""
import os
import types

import pytest

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from app import create_app
from services import gemini


@pytest.fixture
def answer(monkeypatch):
    """Make the next Gemini call return the given text."""
    def _set(text):
        client = types.SimpleNamespace(models=types.SimpleNamespace(
            generate_content=lambda **_: types.SimpleNamespace(text=text)))
        monkeypatch.setattr(gemini, "_client", lambda: client)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        yield _set


def test_bare_list_is_wrapped_under_list_key(answer):
    answer('[{"n": 1}, {"n": 2}]')
    assert gemini.generate_json("p", list_key="slides") == {"slides": [{"n": 1}, {"n": 2}]}


def test_single_bare_item_is_wrapped_not_mistaken_for_the_object(answer):
    answer('[{"n": 1}]')
    assert gemini.generate_json("p", list_key="slides") == {"slides": [{"n": 1}]}


def test_object_inside_a_one_item_list_is_unwrapped(answer):
    answer('[{"slides": [{"n": 1}]}]')
    assert gemini.generate_json("p", list_key="slides") == {"slides": [{"n": 1}]}
    answer('[{"title": "x"}]')
    assert gemini.generate_json("p") == {"title": "x"}


@pytest.mark.parametrize("text", ["[]", "[1, 2]", '"text"', '[{"a": 1}, {"b": 2}]'])
def test_other_shapes_are_still_rejected(answer, text):
    answer(text)
    with pytest.raises(gemini.GeminiError):
        gemini.generate_json("p")
