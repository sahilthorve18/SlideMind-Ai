"""Backup for text steps when Gemini's free quota is spent: Groq's free plan (no card needed). Off without GROQ_API_KEY.
Pictures, embeddings and Google-grounded search stay with Gemini."""
import json
import logging
import os
import time

import requests

log = logging.getLogger(__name__)
URL = "https://api.groq.com/openai/v1/chat/completions"
MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")  # each has its own quota
# The limits page gives 8,000 tokens a minute per model, question and answer together, so long source material is shortened
MAX_CHARS = 16000
MAX_WAIT = 25.0


class GroqError(Exception):
    pass


def _key() -> str:
    try:
        from flask import current_app
        return current_app.config.get("GROQ_API_KEY") or ""
    except RuntimeError:
        return os.environ.get("GROQ_API_KEY", "")


def is_configured() -> bool:
    return bool(_key())


def shorten(text: str, budget: int = MAX_CHARS) -> str:
    """Cuts the longest lines (source passages are one line each) until the text fits. Instructions are short lines and stay whole."""
    if len(text) <= budget:
        return text
    lines = text.split("\n")
    low, high = 200, max(map(len, lines))
    while low < high:
        mid = (low + high + 1) // 2
        if sum(min(len(x), mid) + 1 for x in lines) <= budget:
            low = mid
        else:
            high = mid - 1
    return "\n".join(x if len(x) <= low else x[:low].rsplit(" ", 1)[0] for x in lines)


def _post(body: dict) -> requests.Response:
    try:
        return requests.post(URL, json=body, headers={"Authorization": f"Bearer {_key()}"}, timeout=60)
    except requests.RequestException as e:
        raise GroqError(f"no answer ({type(e).__name__})") from e


def _wait_seconds(r) -> float:
    try:
        return float(r.headers.get("retry-after") or 5)
    except ValueError:
        return 5.0


def chat(messages: list[dict], temperature: float, schema: dict | None = None, as_json: bool = False) -> str:
    """The answer of the first model that has quota left."""
    last = "no model answered"
    for model in MODELS:
        body = {"model": model, "messages": messages, "temperature": temperature}
        if model.startswith("openai/"):
            body["reasoning_effort"] = "low"  # thinking counts against the same small token limit
        if as_json:
            body["response_format"] = ({"type": "json_schema", "json_schema": {"name": "answer", "strict": False, "schema": schema}}
                                       if schema else {"type": "json_object"})
        waited = False
        while True:
            r = _post(body)
            if r.status_code == 429 and not waited and _wait_seconds(r) <= MAX_WAIT:
                waited = True
                time.sleep(_wait_seconds(r) + 0.5)
                continue
            if r.status_code == 400 and (body.get("response_format") or {}).get("type") == "json_schema":
                body["response_format"] = {"type": "json_object"}  # the schema was refused or missed: the prompt still describes the shape
                continue
            break
        if r.status_code in (401, 403):
            log.error("Groq rejected the credentials: check GROQ_API_KEY")
            raise GroqError("credentials rejected")
        if r.ok:
            try:
                text = (r.json()["choices"][0]["message"]["content"] or "").strip()
            except (ValueError, LookupError, TypeError):
                text = ""
            if text:
                log.info("Groq answered with %s", model)
                return text
        last = f"{model}: HTTP {r.status_code}"
        log.warning("Groq %s: %s", last, r.text[:200])
    raise GroqError(last)


def generate_json(prompt: str, system: str | None, temperature: float, schema: dict | None) -> str:
    system = (system or "") + "\nAnswer with one JSON object and nothing else."
    if schema:
        system += "\nJSON schema of the answer: " + json.dumps(schema, separators=(",", ":"))
    return chat([{"role": "system", "content": system.strip()}, {"role": "user", "content": shorten(prompt)}], temperature, schema, as_json=True)


def generate_reply(system: str, history: list[dict]) -> str:
    kept, room = [], MAX_CHARS
    for m in reversed(history):
        text = shorten(m["content"], max(room, 1000))
        kept.insert(0, {"role": "user" if m["role"] == "user" else "assistant", "content": text})
        room -= len(text)
        if room <= 0:
            break
    return chat([{"role": "system", "content": shorten(system)}, *kept], 0.6)
