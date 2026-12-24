"""Which language a deck should be written in, read from the request itself."""
import re

# script range -> language (Devanagari is shared by Hindi and Marathi; naming the language decides)
SCRIPTS = (("\u0900", "\u097F", "Hindi"), ("\u0980", "\u09FF", "Bengali"), ("\u0A00", "\u0A7F", "Punjabi"), ("\u0A80", "\u0AFF", "Gujarati"),
           ("\u0B80", "\u0BFF", "Tamil"), ("\u0C00", "\u0C7F", "Telugu"), ("\u0C80", "\u0CFF", "Kannada"), ("\u0D00", "\u0D7F", "Malayalam"))
NAMES = ("Hindi", "Marathi", "Bengali", "Punjabi", "Gujarati", "Tamil", "Telugu", "Kannada", "Malayalam", "English", "Spanish", "French",
         "German", "Portuguese", "Italian")
_IN_LANGUAGE = re.compile(r"[\s,]*\b(?:(?:written\s+)?in|language\s*[:=]?)\s+(" + "|".join(NAMES) + r")(?:\s+language)?(?=\s*(?:[.,;!)]|$|(?:on|about|for|with)\b))",
                          re.IGNORECASE)
_MARATHI = re.compile(r"(आहे|आणि|करा\b|मराठी|वर\s+सादरीकरण|सादरीकरण)")


def detect(text: str, default: str = "English") -> str:
    m = _IN_LANGUAGE.search(text or "")
    if m:
        return m.group(1).capitalize()
    letters = [ch for ch in text or "" if ch.isalpha()]
    for lo, hi, name in SCRIPTS:
        if sum(lo <= ch <= hi for ch in letters) > max(3, len(letters) * 0.3):
            return "Marathi" if name == "Hindi" and _MARATHI.search(text) else name
    return default


def without_language(topic: str) -> str:
    """'saving water in Hindi' -> 'saving water', so research looks for the subject and not the language."""
    out = " ".join(_IN_LANGUAGE.sub(" ", topic or "").split()).strip(" ,.")
    out = re.sub(rf"^(?:{'|'.join(NAMES)})\s+(?:about|on|for)\s+", "", out, flags=re.IGNORECASE)
    return out if len(out) >= 3 else topic
