"""`call_tool(prompt_name, payload, OutputModel, langs)`: strict structured output from an LLM.

Every call is forced tool use: one tool whose input schema is the Pydantic model's JSON schema,
with `tool_choice` forcing that tool. The tool input is validated with Pydantic; on failure we
retry once with the validation error appended. No free-text parsing anywhere.

Providers: anthropic (Claude), gemini / groq / openai_compat (OpenAI-compatible tool calling,
free tiers), mock (deterministic heuristics, offline). If a real provider fails and
LLM_FALLBACK_TO_MOCK is on, the mock answers so the demo never dead-ends; LlmLog records it.
"""

from __future__ import annotations

import copy
import json
import logging
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings, redact
from app.db import new_session
from app.models import LlmLog

log = logging.getLogger("notesmate.llm")
T = TypeVar("T", bound=BaseModel)
PROMPTS = Path(__file__).parent / "prompts"

LANG_LABEL = {
    "en": "English (simple Indian-school English)",
    "ta": "Tamil (Tamil script; standard Tamil Nadu school-textbook terms, e.g. கர்ணம் for hypotenuse)",
    "hi": "Hindi (Devanagari script; standard NCERT terms)",
    "te": "Telugu (Telugu script)",
    "kn": "Kannada (Kannada script)",
    "ml": "Malayalam (Malayalam script)",
}
# Every other language in the registry (22 scheduled Indian languages + English).
from app import langs as _langs  # noqa: E402

for _l in _langs.LANGS:
    LANG_LABEL.setdefault(_l.code, f"{_l.name_en} ({_l.script} script{', right to left' if _l.rtl else ''})")


class LlmError(Exception):
    pass


# ---------------------------------------------------------------------------------------------
# Schema handling
# ---------------------------------------------------------------------------------------------
def _deref(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, dict):
        if "$ref" in node:
            name = node["$ref"].split("/")[-1]
            return _deref(copy.deepcopy(defs[name]), defs)
        return {k: _deref(v, defs) for k, v in node.items() if k not in ("$defs",)}
    if isinstance(node, list):
        return [_deref(v, defs) for v in node]
    return node


def _strip(node: Any, is_properties: bool = False) -> Any:
    """Drop schema annotations providers dislike (title/default), but never a *property* named so."""
    if isinstance(node, dict):
        if is_properties:
            return {k: _strip(v) for k, v in node.items()}
        return {k: _strip(v, k == "properties") for k, v in node.items() if k not in ("title", "default")}
    if isinstance(node, list):
        return [_strip(v) for v in node]
    return node


def _expand_ml(node: Any, langs: list[str]) -> Any:
    if isinstance(node, dict):
        if node.get("x-ml"):
            out = {"type": "object",
                   "properties": {lang: {"type": "string", "description": LANG_LABEL.get(lang, lang)} for lang in langs},
                   "required": list(langs)}
            if "description" in node:
                out["description"] = node["description"]
            return out
        return {k: _expand_ml(v, langs) for k, v in node.items()}
    if isinstance(node, list):
        return [_expand_ml(v, langs) for v in node]
    return node


@lru_cache(maxsize=64)
def _base_schema(model: type[BaseModel]) -> dict[str, Any]:
    raw = model.model_json_schema()
    return _strip(_deref(raw, raw.get("$defs", {})))


def tool_schema(model: type[BaseModel], langs: list[str]) -> dict[str, Any]:
    return _expand_ml(copy.deepcopy(_base_schema(model)), langs)


def fill_langs(schema: dict[str, Any], data: Any, langs: list[str]) -> Any:
    """Walk data against the *unexpanded* schema; for every ML dict, make sure each language exists
    (falling back to English, then any value). Returns the patched data and a count of fills."""

    def walk(node: dict[str, Any], value: Any) -> Any:
        if not isinstance(node, dict):
            return value
        if node.get("x-ml"):
            if not isinstance(value, dict):
                value = {"en": str(value)} if value is not None else {}
            value = {k: str(v) for k, v in value.items() if isinstance(v, str | int | float)}
            fallback = value.get("en") or next(iter(value.values()), "")
            for lang in langs:
                if not value.get(lang):
                    value[lang] = fallback
            return value
        t = node.get("type")
        if t == "object" and isinstance(value, dict):
            props = node.get("properties", {})
            return {k: walk(props[k], v) if k in props else v for k, v in value.items()}
        if t == "array" and isinstance(value, list):
            return [walk(node.get("items", {}), v) for v in value]
        if "anyOf" in node:
            for option in node["anyOf"]:
                if option.get("type") != "null":
                    return walk(option, value)
        return value

    return walk(schema, data)


def system_prompt(prompt_name: str, langs: list[str]) -> str:
    path = PROMPTS / f"{prompt_name}.md"
    base = path.read_text(encoding="utf-8") if path.exists() else f"Task: {prompt_name}."
    lang_lines = "\n".join(f"- `{lang}`: {LANG_LABEL.get(lang, lang)}" for lang in langs)
    return (
        f"{base.strip()}\n\n## Output languages\nEvery multilingual field is an object with exactly these keys, "
        f"each fully written in that language (not transliterated, not left in English):\n{lang_lines}\n\n"
        "Respond ONLY by calling the provided tool. Never invent facts that are not in the input."
    )


# ---------------------------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------------------------
def active_provider() -> str:
    s = get_settings()
    p = (s.llm_provider or "auto").strip().lower()
    if p != "auto":
        return p
    if s.anthropic_api_key:
        return "anthropic"
    if s.gemini_api_key:
        return "gemini"
    if s.groq_api_key:
        return "groq"
    if s.openai_compat_base_url and s.openai_compat_model:
        return "openai_compat"
    return "mock"


def provider_chain() -> list[tuple[str, str]]:
    """Ordered (provider, model) pairs to try. LLM_PROVIDER=auto -> every configured provider."""
    s = get_settings()
    chosen = (s.llm_provider or "auto").strip().lower()
    order = ["anthropic", "gemini", "groq", "openai_compat"] if chosen == "auto" else [chosen]
    out: list[tuple[str, str]] = []
    for p in order:
        if p == "anthropic" and s.anthropic_api_key:
            out.append(("anthropic", s.anthropic_model))
        elif p == "gemini" and s.gemini_api_key:
            out += [("gemini", m.strip()) for m in s.gemini_model.split(",") if m.strip()]
        elif p == "groq" and s.groq_api_key:
            out += [("groq", m.strip()) for m in s.groq_llm_model.split(",") if m.strip()]
        elif p == "openai_compat" and s.openai_compat_base_url and s.openai_compat_model:
            out.append(("openai_compat", s.openai_compat_model))
    return out


async def _anthropic(model: str, system: str, user: str, tool_name: str, schema: dict[str, Any]) -> dict[str, Any]:
    import anthropic

    s = get_settings()
    client = anthropic.AsyncAnthropic(api_key=s.anthropic_api_key, timeout=s.llm_timeout_s)
    msg = await client.messages.create(
        model=model, max_tokens=8000, system=system,
        tools=[{"name": tool_name, "description": f"Submit the {tool_name} result.", "input_schema": schema}],
        tool_choice={"type": "tool", "name": tool_name},
        messages=[{"role": "user", "content": user}],
    )
    for block in msg.content:
        if getattr(block, "type", None) == "tool_use":
            return dict(block.input)
    raise LlmError("anthropic returned no tool_use block")


BIG_PROMPTS = {"structure_notes": 60.0, "make_quiz": 40.0}  # per-model timeouts; slow model -> next model
SMALL_PROMPT_TIMEOUT_S = 25.0


class ProviderDown(LlmError):
    """Model unavailable / rate-limited / timed out: move on to the next model in the chain."""


async def _openai_compat(provider: str, model: str, system: str, user: str, tool_name: str,
                         schema: dict[str, Any], timeout_s: float | None = None) -> dict[str, Any]:
    s = get_settings()
    if provider == "gemini":
        base, key = s.gemini_base_url, s.gemini_api_key
    elif provider == "groq":
        base, key = s.groq_base_url, s.groq_api_key
    else:
        base, key = s.openai_compat_base_url, s.openai_compat_api_key
    body: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "tools": [{"type": "function", "function": {"name": tool_name, "description": f"Submit the {tool_name} result.",
                                                    "parameters": schema}}],
        # One tool + "required" == forced tool use; universally supported by compatible APIs.
        "tool_choice": "required",
        "temperature": 0.2,
    }
    if provider == "gemini" and "lite" not in model:
        body["reasoning_effort"] = "low"  # thinking models: low effort = ~10 s notes instead of a minute
    try:
        async with httpx.AsyncClient(timeout=timeout_s or s.llm_timeout_s) as client:
            r = await client.post(f"{base.rstrip('/')}/chat/completions", json=body,
                                  headers={"Authorization": f"Bearer {key}"})
            if r.status_code == 400 and "tool_choice" in r.text:
                body["tool_choice"] = {"type": "function", "function": {"name": tool_name}}
                r = await client.post(f"{base.rstrip('/')}/chat/completions", json=body,
                                      headers={"Authorization": f"Bearer {key}"})
    except httpx.TimeoutException as e:
        raise ProviderDown(f"{provider}/{model} timed out") from e
    if r.status_code in (404, 429) or r.status_code >= 500 or (r.status_code == 400 and "tool_use_failed" in r.text):
        raise ProviderDown(f"{provider}/{model} {r.status_code}: {r.text[:300]}")
    if r.status_code != 200:
        raise LlmError(f"{provider}/{model} {r.status_code}: {r.text[:400]}")
    data = r.json()
    try:
        calls = data["choices"][0]["message"].get("tool_calls") or []
        args = calls[0]["function"]["arguments"]
    except (KeyError, IndexError) as e:
        raise LlmError(f"{provider} returned no tool call: {json.dumps(data)[:400]}") from e
    return json.loads(args) if isinstance(args, str) else dict(args)


async def _raw_call(provider: str, model: str, system: str, user: str, tool_name: str,
                    schema: dict[str, Any], timeout_s: float | None = None) -> dict[str, Any]:
    if provider == "anthropic":
        return await _anthropic(model, system, user, tool_name, schema)
    if provider in ("gemini", "groq", "openai_compat"):
        return await _openai_compat(provider, model, system, user, tool_name, schema, timeout_s)
    raise LlmError(f"unknown LLM provider {provider}")


def _log(prompt_name: str, provider: str, model: str | None, t0: float, ok: bool, retried: bool, fell_back: bool,
         error: str | None) -> None:
    try:
        with new_session() as session:
            session.add(LlmLog(prompt_name=prompt_name, provider=provider, model=model,
                               latency_ms=int((time.perf_counter() - t0) * 1000), ok=ok, retried=retried,
                               fell_back_to_mock=fell_back, error=error))
            session.commit()
    except Exception:  # noqa: BLE001 - logging must never break a request
        log.exception("could not write LlmLog")


async def call_tool(prompt_name: str, payload: dict[str, Any], output_model: type[T],
                    langs: list[str] | None = None) -> T:
    langs = list(dict.fromkeys(langs or ["en"]))
    t0 = time.perf_counter()
    base_schema = _base_schema(output_model)
    chain = [] if active_provider() == "mock" else provider_chain()

    if not chain:
        from app.llm import mock

        result = mock.handle(prompt_name, payload, output_model, langs)
        _log(prompt_name, "mock", "heuristic", t0, True, False, False, None)
        return result

    schema = tool_schema(output_model, langs)
    system = system_prompt(prompt_name, langs)
    base_user = json.dumps(payload, ensure_ascii=False, default=str)
    tool_name = f"submit_{prompt_name}"
    timeout_s = BIG_PROMPTS.get(prompt_name, SMALL_PROMPT_TIMEOUT_S)
    retried = False
    error: str | None = None
    for provider, model in chain:
        user = base_user
        for attempt in range(2):  # one retry with the validation error appended
            try:
                raw = await _raw_call(provider, model, system, user, tool_name, schema, timeout_s)
                raw = fill_langs(base_schema, raw, langs)
                result = output_model.model_validate(raw)
                _log(prompt_name, provider, model, t0, True, retried, False, None)
                return result
            except ValidationError as e:
                error = redact(f"{provider}/{model} validation: {e}")[:1500]
                log.warning("LLM %s validation failed on %s (attempt %d): %s", prompt_name, model, attempt + 1, error[:300])
                user = (base_user + "\n\nYour previous tool call failed validation:\n" + error
                        + "\nCall the tool again with valid input.")
                retried = True
            except ProviderDown as e:
                error = redact(str(e))[:1500]
                log.warning("LLM %s: %s, trying next model", prompt_name, error[:200])
                retried = True
                break
            except (LlmError, httpx.HTTPError, json.JSONDecodeError) as e:
                error = redact(f"{provider}/{model}: {e}")[:1500]
                log.warning("LLM %s provider error on %s (attempt %d): %s", prompt_name, model, attempt + 1, error[:300])
                retried = True
            except Exception as e:  # noqa: BLE001 - SDK errors (rate limits etc.)
                error = redact(f"{provider}/{model}: {e!r}")[:1500]
                log.warning("LLM %s unexpected error on %s: %s", prompt_name, model, error[:300])
                retried = True
                break

    last = chain[-1]
    if get_settings().llm_fallback_to_mock:
        from app.llm import mock

        log.error("LLM %s failed on every provider, falling back to mock: %s", prompt_name, (error or "")[:200])
        result = mock.handle(prompt_name, payload, output_model, langs)
        _log(prompt_name, last[0], last[1], t0, False, retried, True, error)
        return result
    _log(prompt_name, last[0], last[1], t0, False, retried, False, error)
    raise LlmError(f"{prompt_name} failed on every provider: {error}")
