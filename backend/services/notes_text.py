"""Speaker notes are plain text, but a model sometimes answers with a list of sentences. Older decks saved such
lists as their Python text ("['First.', 'Second.']"); both forms are turned back into prose here."""
import ast


def notes_to_text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        return " ".join(t for t in (notes_to_text(v) or "" for v in value) if t).strip()
    if isinstance(value, dict):
        return notes_to_text(value.get("text") or value.get("notes") or list(value.values()))
    text = str(value)
    s = text.strip()
    if s.startswith(("['", '["')):
        end = s.rfind("]")
        if end > 0:
            try:
                parsed = ast.literal_eval(s[:end + 1])
            except (ValueError, SyntaxError, MemoryError, RecursionError):
                return text
            if isinstance(parsed, list) and all(isinstance(x, str) for x in parsed):
                # anything after the list (a sourcing note, for example) is kept
                return " ".join(x.strip() for x in [*parsed, s[end + 1:]] if x.strip())
    return text
