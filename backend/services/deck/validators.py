"""Hard checks on slide specs. A failure triggers one repair pass, then a safe fallback built only from real facts."""
import logging
import re

from .blocks import SMALL, block_text, normalize_blocks

log = logging.getLogger(__name__)

PLANNING_WORDS = ("slide goal", "purpose:", "this slide will", "this slide shows", "talking point", "placeholder", "lorem", "tbd", "todo",
                  "insert ", "your text here", "example text", "[")
KNOWN_FILLER = ("10x", "99.4%", "0s friction", "slidemind next-gen", "design standard")
AUTO_LABEL = re.compile(r"\b(Pillar|Phase|Stage|Step|Point|Item|Feature)\s+\d\b", re.I)
NUM = re.compile(
    r"(?<![\w.])(\d[\d,]*(?:\.\d+)?(?:\s*(?:percent|pct|thousand|million|billion|trillion)\b|[%xX+]|(?:bn|mn|mm|[kmbt])(?![a-zA-Z0-9_]))?)(?![\w])",
    re.I,
)
_NUM_MULT = {
    "k": 1e3, "thousand": 1e3,
    "m": 1e6, "mn": 1e6, "mm": 1e6, "million": 1e6,
    "b": 1e9, "bn": 1e9, "billion": 1e9,
    "t": 1e12, "trillion": 1e12,
}
_DOC_ATTRIBUTION_RE = re.compile(
    r"\b("
    r"per the (?:document|report|pdf|file|paper|source|slides?|text)|"
    r"according to (?:the )?(?:document|report|pdf|file|source|study|company)|"
    r"from the (?:document|report|pdf|file|source)|"
    r"revenue|arr|mrr|ebitda|profit margin|valuation|headcount|burn rate|"
    r"our (?:company|team|product|customers|users)|this (?:company|quarter|fiscal year)"
    r")\b",
    re.I,
)
MAX_GENERAL_NUMERIC_FACTS = 2

_FILLER_TEMPLATE_RE = re.compile(
    r"\b(?:is|are)\s+(?:important|essential|crucial|vital|critical|key|necessary|valuable|helpful)\s+(?:for|to)\b"
    r"|\b(?:business\s+executives?|senior\s+leaders?|executives?|modern\s+businesses?|organizations?|enterprises?|companies|stakeholders?)"
    r"\s+(?:value|prioritize|need|seek|benefit\s+from|rely\s+on|recognize|appreciate|demand)\b",
    re.I,
)
_GENERIC_BUZZWORDS = {
    "about", "across", "advantage", "align", "aligns", "alignment", "all", "allows", "also", "always",
    "and", "another", "approach", "are", "around", "because", "become", "becomes", "been", "benefit",
    "benefits", "best", "better", "both", "build", "builds", "building", "business", "businesses", "but",
    "can", "cannot", "capability", "capabilities", "challenge", "challenges", "change", "clarity", "clear",
    "clearly", "close", "closely", "collaborate", "collaboration", "communication", "company", "companies",
    "competitive", "comprehensive", "continuous", "core", "create", "creates", "creating", "critical",
    "crucial", "culture", "current", "customer", "customers", "data", "day", "decision", "decisions",
    "deliver", "delivers", "delivering", "delivery", "demand", "design", "designs", "develop", "development",
    "different", "digital", "direction", "diverse", "drive", "drives", "driving", "dynamic", "each",
    "effective", "effectively", "effectiveness", "efficiency", "efficient", "effort", "efforts", "element",
    "elements", "empower", "empowered", "enable", "enables", "enabling", "engagement", "enhance", "ensures",
    "ensure", "ensuring", "enterprise", "enterprises", "environment", "essential", "even", "every", "everyone",
    "everything", "excellence", "executive", "executives", "experience", "experiences", "factor", "factors",
    "fast", "faster", "feedback", "flexibility", "focus", "focused", "following", "for", "framework", "from",
    "full", "function", "future", "gain", "gains", "general", "get", "global", "goal", "goals", "good",
    "great", "greater", "grow", "growing", "growth", "have", "having", "help", "helps", "helping", "high",
    "higher", "how", "human", "idea", "ideas", "impact", "important", "importance", "improve", "improves",
    "improving", "improvement", "include", "includes", "including", "increase", "increases", "increasing",
    "industry", "information", "initiative", "initiatives", "innovate", "innovation", "innovative", "insight",
    "insights", "integrate", "integration", "into", "invest", "investing", "investment", "issue", "issues",
    "its", "keep", "key", "large", "larger", "lead", "leader", "leaders", "leadership", "learn", "learning",
    "leverage", "leveraging", "like", "long", "longer", "make", "makes", "making", "manage", "management",
    "manages", "many", "market", "markets", "matter", "matters", "maximize", "maximizing", "meaningful",
    "method", "methodology", "metrics", "modern", "more", "most", "much", "must", "necessary", "need",
    "needs", "new", "next", "objectives", "often", "only", "operational", "operations", "opportunities",
    "opportunity", "optimize", "optimizes", "optimizing", "organization", "organizational", "organizations",
    "other", "others", "our", "outcome", "outcomes", "output", "overall", "overview", "own", "partners",
    "people", "performance", "pillar", "pillars", "plan", "planning", "plans", "platform", "point",
    "points", "positive", "potential", "power", "powerful", "practice", "practices", "principle",
    "principles", "prioritize", "priorities", "priority", "proactive", "process", "processes", "product",
    "productivity", "products", "program", "progress", "project", "projects", "promote", "provide",
    "provides", "purpose", "purposeful", "quality", "quickly", "rapidly", "reach", "real", "recognize",
    "reliable", "rely", "requirement", "requirements", "resilient", "resource", "resources", "respective",
    "responsible", "result", "results", "revenue", "right", "role", "roles", "scalable", "scale", "scope",
    "seamless", "seamlessly", "section", "see", "seek", "senior", "service", "services", "several", "share",
    "shared", "short", "should", "significant", "simple", "simply", "since", "smart", "solution", "solutions",
    "some", "speed", "stakeholder", "stakeholders", "standard", "standards", "stay", "staying", "step",
    "steps", "stories", "story", "strategic", "strategies", "strategy", "streamline", "strong", "stronger",
    "structure", "structured", "success", "successful", "successfully", "such", "support", "supports",
    "supporting", "sustainable", "sustainability", "synergy", "system", "systematic", "systems", "take",
    "target", "targets", "team", "teams", "teamwork", "tech", "technologies", "technology", "term", "terms",
    "than", "that", "their", "them", "themselves", "then", "there", "these", "they", "thing", "things",
    "this", "those", "though", "thought", "through", "time", "timely", "today", "together", "tool", "tools",
    "top", "toward", "towards", "track", "training", "transform", "transformation", "trend", "trends",
    "trust", "understand", "understanding", "unique", "unlock", "use", "used", "useful", "user", "users",
    "using", "valuable", "value", "values", "various", "very", "vision", "vital", "way", "ways", "well",
    "what", "when", "where", "which", "while", "who", "why", "will", "with", "within", "without", "work",
    "workflow", "workflows", "working", "workplace", "world", "would", "your",
}


def _stem_token(tok: str) -> str:
    w = tok.lower().strip("'-")
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("es") and not w.endswith("ses"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _topic_noun_pool(facts: list[dict], user_text: str, source_text: str) -> set[str]:
    corpus = " ".join([user_text or "", source_text or ""] + [str(f.get("claim") or "") for f in (facts or [])])
    pool: set[str] = set()
    for tok in re.findall(r"[A-Za-z][A-Za-z0-9'-]{2,}", corpus):
        low = tok.lower()
        if low in _GENERIC_BUZZWORDS:
            continue
        pool.add(low)
        pool.add(_stem_token(low))
    return pool


def _has_named_entity(line: str) -> bool:
    """Detect acronyms, CamelCase identifiers, or mid-sentence capitalized proper nouns."""
    words = re.findall(r"[A-Za-z][A-Za-z0-9'-]*", line)
    if not words:
        return False
    for idx, w in enumerate(words):
        if re.search(r"[A-Z]{2,}", w):
            return True
        if re.search(r"[a-z][A-Z]", w):
            return True
        if idx > 0 and w[0].isupper() and len(w) >= 3 and w.lower() not in _GENERIC_BUZZWORDS:
            return True
    return False


def is_generic_filler_line(
    line: str,
    facts: list[dict],
    user_text: str = "",
    source_text: str = "",
    slide_number: int | None = None,
) -> bool:
    """Return True when a multi-word copy line is generic filler lacking numbers, named entities, and topic nouns."""
    s = str(line or "").strip()
    words = re.findall(r"[A-Za-z][A-Za-z0-9'-]*", s)
    if len(words) < 4:
        return False
    if re.search(r"\d", s):
        return False
    if _has_named_entity(s):
        return False

    def _reject(rule: str) -> bool:
        log.info(
            "filler_validator rejected slide=%s rule=%s line=%r",
            slide_number if slide_number is not None else "unknown",
            rule,
            s[:120],
        )
        return True

    if _FILLER_TEMPLATE_RE.search(s):
        return _reject("filler_template_regex")
    topic_pool = _topic_noun_pool(facts, user_text, source_text)
    line_specific = set()
    for w in words:
        low = w.lower()
        if len(low) >= 3 and low not in _GENERIC_BUZZWORDS:
            line_specific.add(low)
            line_specific.add(_stem_token(low))
    if not line_specific:
        return _reject("no_specific_tokens")
    if topic_pool and not (line_specific & topic_pool):
        return _reject("no_topic_overlap")
    return False


def _norm_num(s: str) -> str:
    raw = str(s).strip().lower().replace(",", "").rstrip(".")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(percent|pct|thousand|million|billion|trillion|bn|mn|mm|[%kmbtx+])?", raw)
    if not m or len(m.group(1)) > 40:  # no real figure is that long, and it does not fit a number
        return raw.rstrip("%+.")
    val_str, suf = m.group(1), (m.group(2) or "").strip()
    if suf == "x":
        val = float(val_str)
        return f"{int(round(val))}x" if abs(val - round(val)) < 1e-6 else f"{val:g}x"
    val = float(val_str) * _NUM_MULT.get(suf, 1.0)
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:g}"


def _named_scales(text: str) -> list[float]:
    """1, plus the size of every unit word in the text: 8.27 on a chart titled 'Value (trillion)' means 8.27 trillion."""
    words = set(re.findall(r"thousand|million|billion|trillion", text.lower()))
    words |= {m.lower() for m in re.findall(r"(?<![A-Za-z])(bn|mn)(?![A-Za-z])", text, re.I)}
    return [1.0] + [_NUM_MULT[w] for w in sorted(words)]


def fact_number_pool(facts: list[dict], user_text: str = "") -> set[str]:
    pool = set()
    for f in facts:
        for src in (f.get("claim", ""), str(f.get("number") or "")):
            pool.update(_norm_num(m) for m in NUM.findall(src))
    pool.update(_norm_num(m) for m in NUM.findall(user_text or ""))
    return pool


def untraced_numbers(text: str, pool: set[str], allow_small: bool = True) -> list[str]:
    bad = []
    for m in NUM.findall(text):
        n = _norm_num(m)
        if allow_small and re.fullmatch(r"\d{1,2}", n) and int(n) <= 12:
            continue  # counts and ordinals ("3 roles", "step 2") derive from the structure itself
        if n not in pool:
            bad.append(m)
    return bad


def filter_grounded_facts(facts: list[dict], user_text: str, passages: list[dict], web: str) -> list[dict]:
    """Drop facts whose numbers (>12) contradict or spoof their attributed source ('user', exact 'P#' id, or 'W').
    - Expands suffixes/words by value (2.5M == 2.5 million, $10bn == $10B, $1.2k == $1,200, 30% == 30 percent).
    - Ties passage citations strictly to the cited passage's own text (p_map[src]).
    - When documents/web exist, drops numeric 'general' claims with document/proprietary phrasing, caps non-doc numeric
      general facts at MAX_GENERAL_NUMERIC_FACTS (2), and marks them unverified=True."""
    p_map = {p.get("id"): p.get("text", "") for p in (passages or []) if isinstance(p, dict) and p.get("id")}
    per_passage_pools = {pid: {_norm_num(m) for m in NUM.findall(txt)} for pid, txt in p_map.items()}
    all_passage_pool = set().union(*per_passage_pools.values()) if per_passage_pools else set()
    user_pool = {_norm_num(m) for m in NUM.findall(user_text or "")}
    web_pool = {_norm_num(m) for m in NUM.findall(web or "")}
    combined_pool = user_pool | all_passage_pool | web_pool
    has_material = bool(p_map or (web and web.strip()))

    kept = []
    general_numeric_count = 0
    for f in facts:
        src = str(f.get("source") or "general").strip()
        text = f"{f.get('claim', '')} {f.get('number') or ''}"
        nums = untraced_numbers(text, set(), allow_small=True)
        if nums:
            norm_nums = [_norm_num(x) for x in nums]
            if src == "general":
                if has_material:
                    if _DOC_ATTRIBUTION_RE.search(text):
                        log.warning("Dropped ungrounded fact (source=general, reason=document/proprietary wording): %s", f.get("claim", "")[:140])
                        continue
                    if any(n not in combined_pool for n in norm_nums):
                        if general_numeric_count >= MAX_GENERAL_NUMERIC_FACTS:
                            log.warning("Dropped ungrounded fact (source=general, reason=general numeric cap reached): %s", f.get("claim", "")[:140])
                            continue
                        general_numeric_count += 1
                        f = {**f, "unverified": True}
            else:
                drop_reason = None
                if src == "user":
                    if any(n not in user_pool for n in norm_nums):
                        drop_reason = "not in user request"
                elif src.upper() in ("W", "WEB"):
                    if any(n not in web_pool for n in norm_nums):
                        drop_reason = "not in web text"
                elif src in per_passage_pools:
                    if any(n not in per_passage_pools[src] for n in norm_nums):
                        drop_reason = f"not in cited passage {src}"
                else:
                    if any(n not in combined_pool for n in norm_nums):
                        drop_reason = f"unrecognized source '{src}'"
                if drop_reason:
                    log.warning("Dropped ungrounded fact (source=%s, reason=%s): %s", src, drop_reason, f.get("claim", "")[:140])
                    continue
        kept.append(f)
    return kept


_META_RE = re.compile(
    r"\b(this|the|our|your) (pitch|presentation|deck|slides?|slideshow)\b|\b(target|intended) audience\b|\baudience of\b", re.I)
_TRUISM_RE = re.compile(
    r"\b(plays?|has|have) an? (key|crucial|vital|important|significant|essential|major|central) (role|part|impact)\b"
    r"|\b(is|are|remains?) (very |extremely |increasingly |more )?(important|crucial|essential|vital|key|critical|necessary)\b"
    r"|\ba wide (range|variety) of\b|\bmany (people|factors|ways|benefits|challenges)\b|\bin today's\b", re.I)


def _is_specific(f: dict) -> bool:
    claim = str(f.get("claim") or "")
    return bool(re.search(r"\d", claim)) or _has_named_entity(claim)


def specific_count(facts: list[dict]) -> int:
    """Facts that come from material (not general knowledge) and carry a figure or a name."""
    return sum(1 for f in facts if f.get("source") != "general" and _is_specific(f))


def drop_empty_facts(facts: list[dict], keep_at_least: int = 6) -> list[dict]:
    """Remove statements about the presentation itself, then truisms while enough facts remain."""
    kept = [f for f in facts if not _META_RE.search(str(f.get("claim") or ""))] or facts
    empty = [f for f in kept if _TRUISM_RE.search(str(f.get("claim") or "")) and not _is_specific(f)]
    for f in empty:
        if len(kept) <= keep_at_least:
            break
        kept = [k for k in kept if k is not f]
    return kept


def _main_block(spec: dict) -> str:
    return next((b["type"] for b in normalize_blocks(spec.get("blocks")) if b["type"] not in SMALL), "")


def variety_problems(specs: dict, items: list[dict], facts: list[dict]) -> dict[int, list[str]]:
    """Deck-level check: {slide number: what to change} when cards repeat, or when figures never become a visual."""
    fmap = {f["id"]: f for f in facts}
    order = [i for i in items if i["n"] in specs and specs[i["n"]].get("kind", "content") == "content"]
    main = {i["n"]: _main_block(specs[i["n"]]) for i in order}
    out: dict[int, list[str]] = {}

    def slide_facts(i):
        ids = i.get("fact_ids")
        return [fmap[x] for x in (ids if isinstance(ids, list) else []) if x in fmap]

    if not {"chart", "stat_row", "comparison_table"} & set(main.values()):
        with_figures = [(sum(1 for f in slide_facts(i) if f.get("number")), i["n"]) for i in order]
        best = max(with_figures, default=(0, 0))
        if best[0] >= 2:
            out[best[1]] = ["show this slide's figures as a chart (values in the same unit) or a stat_row, not as text"]
    cards = [i for i in order if main[i["n"]] == "cards" and i["n"] not in out]
    allowed = max(1, round(len(order) / 3))
    for i in cards[allowed:]:
        kinds = {f.get("kind") for f in slide_facts(i)}
        hint = ("a timeline" if "date" in kinds else "steps" if "process_step" in kinds else "a diagram of how the parts connect" if kinds & {"state", "role"}
                else "a comparison_table, steps, a diagram or one strong quote/callout with a stat_row")
        out[i["n"]] = [f"too many slides in this deck use cards; rebuild this one as {hint}, using the same facts"]
    return out


def validate_slide(spec: dict, facts: list[dict], user_text: str, source_text: str = "") -> list[str]:
    errors = []
    kind = spec.get("kind", "content")
    title = str(spec.get("title", "")).strip()
    if not title:
        errors.append("missing title")
    elif kind == "content" and len(title.split()) < 3:
        errors.append("title must be a full takeaway sentence, not a topic label")
    if len(title) > 95:
        errors.append("title longer than 95 characters")
    blocks = normalize_blocks(spec.get("blocks"))
    if kind == "content" and not blocks:
        errors.append("no block had its required fields filled (pick a block type the facts can support)")
    raw_n = len(spec.get("blocks") or [])
    if kind == "content" and raw_n and raw_n > len(blocks):
        errors.append(f"{raw_n - len(blocks)} block(s) were incomplete or invalid and were dropped")
    # chart values are checked below together with the unit the chart names, so they are left out of the plain text here
    text = " ".join([title, spec.get("tagline", "") or ""] + [
        block_text({**b, "series": [{"name": s["name"]} for s in b["series"]]} if b["type"] == "chart" else b) for b in blocks])
    low = text.lower()
    for w in PLANNING_WORDS:
        if w in low:
            errors.append(f"planning/placeholder text found: '{w.strip()}'")
    for w in KNOWN_FILLER:
        if w in low and w not in (user_text + " " + source_text).lower():
            errors.append(f"filler text not in the sources: '{w}'")
    m = AUTO_LABEL.search(text)
    if m and m.group(0).lower() not in (user_text + " " + source_text).lower():
        errors.append(f"auto-generated label '{m.group(0)}' (name the item from the facts)")
    pool = fact_number_pool(facts, user_text)
    bad = untraced_numbers(text, pool)
    if bad:
        errors.append("numbers not found in the fact sheet: " + ", ".join(sorted(set(bad))[:6]))
    for b in blocks:
        if b["type"] == "chart":
            for s in b["series"]:
                scales = _named_scales(" ".join([title, b["title"], b["unit"], s["name"]]))
                for v in s["values"]:
                    if not any(_norm_num(f"{abs(v) * k:.6f}") in pool for k in scales):
                        errors.append(f"chart value {v:g} is not in the fact sheet (if the facts say million, billion or trillion, "
                                      "name that unit in the chart title and use one unit for all values)")
                        break
    if kind == "content":
        candidate_lines: list[str] = []
        for b in blocks:
            bt = b["type"]
            if bt in ("cards", "steps"):
                for it in b["items"]:
                    line = f"{it.get('title', '')} {it.get('body', '')}".strip()
                    if line:
                        candidate_lines.append(line)
            elif bt == "bullets":
                candidate_lines.extend(str(it).strip() for it in b["items"] if str(it).strip())
            elif bt == "timeline":
                for it in b["items"]:
                    line = f"{it.get('when', '')} {it.get('title', '')} {it.get('body', '')}".strip()
                    if line:
                        candidate_lines.append(line)
            elif bt in ("callout", "headline"):
                if str(b.get("text") or "").strip():
                    candidate_lines.append(str(b["text"]).strip())
        for line in candidate_lines:
            if is_generic_filler_line(line, facts, user_text, source_text, slide_number=spec.get('position') or spec.get('slide_number')):
                errors.append(f"generic filler line lacking concrete specifics: '{line[:80]}'")
                break
    return errors


def _text_bbox(item: dict) -> tuple[float, float, float, float]:
    """Effective bounding box (x0, y0, x1, y1 in inches) covering both box bounds and wrapped glyph spill."""
    from . import fit as F
    from .tokens import font_kind

    x = float(item.get("x", 0.0))
    y = float(item.get("y", 0.0))
    w = max(float(item.get("w", 0.0)), 0.0)
    h = max(float(item.get("h", 0.0)), 0.0)
    txt = str(item.get("text") or "")
    size = float(item.get("size", 14) or 14)
    bold = bool(item.get("bold", False))
    serif = font_kind(item.get("font") or "")
    lines = F.wrap(txt, max(w, 0.05), size, bold, serif)
    rendered_h = F.height_in(len(lines), size)
    max_line_w = max((F.text_width_in(ln, size, bold, serif) for ln in lines), default=0.0)

    x1 = x + max(w, max_line_w)
    valign = item.get("valign", "t")
    if valign == "m":
        extra = max(0.0, (rendered_h - h) / 2.0)
        y0, y1 = y - extra, y + h + extra
    elif valign == "b":
        y0, y1 = min(y, y + h - rendered_h), y + h
    else:
        y0, y1 = y, max(y + h, y + rendered_h)
    return x, y0, x1, y1


def assert_no_text_overlap(scene: dict, eps: float = 0.015) -> None:
    """Assert that no two non-empty text primitives in `scene` overlap by more than `eps` inches."""
    texts = [
        p for p in (scene.get("items") or [])
        if p.get("k") == "text" and str(p.get("text") or "").strip()
    ]
    boxes = [(_text_bbox(p), p) for p in texts]
    for i in range(len(boxes)):
        (ax0, ay0, ax1, ay1), a = boxes[i]
        for j in range(i + 1, len(boxes)):
            (bx0, by0, bx1, by1), b = boxes[j]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox > eps and oy > eps:
                raise AssertionError(
                    f"Overlapping text items ({ox:.3f}x{oy:.3f} in): "
                    f"{a.get('text')!r} [{ax0:.2f},{ay0:.2f}..{ax1:.2f},{ay1:.2f}] vs "
                    f"{b.get('text')!r} [{bx0:.2f},{by0:.2f}..{bx1:.2f},{by1:.2f}]"
                )
