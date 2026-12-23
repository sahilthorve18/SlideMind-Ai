"""Free research from Wikipedia: no key, no quota. Every article becomes a passage with its own id and URL, so a fact
can be checked against the exact page it was taken from."""
import logging
import re
import threading
import time

import requests

from services.deck.image_search import USER_AGENT

log = logging.getLogger(__name__)

HEADERS = {"User-Agent": USER_AGENT}
TIMEOUT = 8
MAX_PAGES = 6
PAGE_CHARS = 2600
CACHE_SECONDS = 6 * 3600
LANG_CODES = {
    "english": "en", "hindi": "hi", "marathi": "mr", "bengali": "bn", "tamil": "ta", "telugu": "te", "gujarati": "gu",
    "kannada": "kn", "malayalam": "ml", "punjabi": "pa", "urdu": "ur", "spanish": "es", "french": "fr", "german": "de",
    "japanese": "ja", "chinese": "zh", "portuguese": "pt", "arabic": "ar", "korean": "ko", "italian": "it",
}
_END_SECTIONS = re.compile(r"\n==+ *(See also|References|External links|Further reading|Notes|Bibliography|Citations|Sources) *==+.*", re.S | re.I)
_STOP = set("the a an and or of for in on to with how why what when is are was were be by from about into as at it its this that "
            "pitch presentation slides deck".split())

_cache: dict[tuple, tuple[float, object]] = {}
_cache_lock = threading.Lock()
# Wikipedia asks clients to send requests one at a time and refuses bursts, so every job in this process takes turns
_turn = threading.Lock()
GAP_SECONDS = 0.12


def _paced_get(url: str, params: dict):
    for attempt in range(3):
        with _turn:
            r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            time.sleep(GAP_SECONDS)
            if r.status_code != 429 or attempt == 2:
                break
            try:
                wait = float(r.headers.get("Retry-After") or 0)
            except ValueError:
                wait = 0
            time.sleep(min(max(wait, 1.5 * (attempt + 1)), 6))  # held on purpose: nobody else should ask meanwhile
    r.raise_for_status()
    return r.json()


def lang_code(language: str | None) -> str:
    return LANG_CODES.get(str(language or "").strip().lower(), "en")


def _get(lang: str, **params):
    """One API call. The host is always <known language>.wikipedia.org; only the query comes from outside."""
    if lang not in LANG_CODES.values():
        raise ValueError("unknown language")
    key = (lang, tuple(sorted(params.items())))
    with _cache_lock:
        hit = _cache.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]
    data = _paced_get(f"https://{lang}.wikipedia.org/w/api.php", {"action": "query", "format": "json", "formatversion": 2, **params})
    with _cache_lock:
        if len(_cache) > 200:
            _cache.clear()
        _cache[key] = (time.monotonic() + CACHE_SECONDS, data)
    return data


def _terms(text: str) -> set[str]:
    return {w for w in re.findall(r"\w{3,}", str(text).lower()) if w not in _STOP}


def _best_parts(extract: str, terms: set[str]) -> str:
    """The introduction, then the paragraphs that say most about the topic, preferring ones with figures, in page order."""
    body = _END_SECTIONS.sub("", extract)
    paras = [re.sub(r"\s+", " ", p).strip() for p in body.split("\n") if len(p.strip()) > 60 and not p.startswith("=")]
    if not paras:
        return ""
    picked, used = {0}, len(paras[0][:900])

    def score(i):
        p = paras[i]
        words = _terms(p)
        return len(words & terms) * 2 + min(len(re.findall(r"\d[\d,.]*", p)), 6)

    for i in sorted(range(1, len(paras)), key=lambda i: (-score(i), i)):
        if used >= PAGE_CHARS or score(i) < 2:
            break
        picked.add(i)
        used += len(paras[i][:700])
    return " ".join(paras[i][:900 if i == 0 else 700] for i in sorted(picked))[:PAGE_CHARS + 700]


def research(queries: list[tuple[str, str]], topic: str) -> list[dict]:
    """queries: [(language code, search words)]. Returns [{title, url, text}], best matches first."""
    def search(q):
        lang, words = q
        try:
            return [(lang, h["title"]) for h in _get(lang, list="search", srsearch=words[:200], srlimit=2)["query"]["search"]]
        except Exception as e:  # noqa: BLE001
            log.warning("Wikipedia search failed (%s, %r): %s", lang, words[:60], e)
            return []

    queries = list(dict.fromkeys((l, " ".join(str(w).split())) for l, w in queries if str(w).strip()))[:6]
    if not queries:
        return []
    hits = [search(q) for q in queries]
    # first result of every query, then the second ones
    order = [h[i] for i in range(2) for h in hits if len(h) > i]
    terms = _terms(topic + " " + " ".join(w for _, w in queries))

    def fetch(page):
        lang, title = page
        try:
            p = _get(lang, prop="extracts|info", inprop="url", explaintext=1, titles=title, redirects=1)["query"]["pages"][0]
            text = _best_parts(p.get("extract") or "", terms)
            if len(text) < 200 or "may refer to:" in text[:200]:
                return None
            return {"title": p["title"], "url": p["fullurl"], "text": text}
        except Exception as e:  # noqa: BLE001
            log.warning("Wikipedia page failed (%s, %r): %s", lang, title, e)
            return None

    found = [r for r in map(fetch, list(dict.fromkeys(order))[:MAX_PAGES]) if r]
    return list({r["url"]: r for r in found}.values())
