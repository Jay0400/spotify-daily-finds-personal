"""Language-model helpers: which provider to use, one chat call, and JSON extraction.

Free providers (Groq, Gemini, Ollama) are called through their OpenAI-compatible
/chat/completions endpoint. Claude goes through the Anthropic SDK in daily_finds.claude_rank.
"""

from __future__ import annotations

import json
import os
import re

import requests

from .config import settings
from .log import log

S = settings()
PROVIDERS: dict[str, dict] = S["llm"]["providers"]


def has_claude_key() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def pick_ranker(cfg: dict) -> str:
    """Which ranker to use; 'auto' takes the first provider with a key in the env, then Claude."""
    choice = (cfg.get("ranker") or "auto").lower()
    key_env = (PROVIDERS.get(choice) or {}).get("key_env")
    if key_env and not os.environ.get(key_env):
        log(f"ranker is {choice} but {key_env} is not set")
        return "none"
    if choice == "claude" and not has_claude_key():
        log("ranker is claude but ANTHROPIC_API_KEY is not set")
        return "none"
    if choice != "auto":
        return choice
    for name in S["llm"]["auto_order"]:
        if os.environ.get(PROVIDERS[name]["key_env"] or "-"):
            return name
    return "claude" if has_claude_key() else "none"


def chat(
    provider: str,
    model: str,
    system: str,
    prompt: str,
    *,
    temperature: float,
    max_tokens: int,
    timeout_s: float,
) -> str:
    """One chat completion; returns the answer text. Raises RuntimeError on HTTP errors or
    when the answer was cut off by max_tokens."""
    p = PROVIDERS[provider]
    headers = {"Content-Type": "application/json"}
    if p.get("key_env"):
        headers["Authorization"] = f"Bearer {os.environ[p['key_env']]}"
    body = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    }
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"  # keep thinking short; the output budget is tight
    url = f"{p['base_url']}/chat/completions"
    r = requests.post(url, headers=headers, timeout=timeout_s, json=body)
    if r.status_code == 400 and "json" in r.text.lower():
        body.pop("response_format")  # strict JSON mode tripped; parse the text ourselves
        r = requests.post(url, headers=headers, timeout=timeout_s, json=body)
    if r.status_code != 200:
        raise RuntimeError(f"{provider} HTTP {r.status_code}: {r.text[:300]}")
    choice = r.json()["choices"][0]
    if choice.get("finish_reason") == "length":
        raise RuntimeError(f"{provider}'s answer was cut off")
    return choice["message"].get("content") or ""


def extract_json(text: str) -> dict | None:
    """The first {...} object in a model answer; tolerates <think> blocks and ``` fences."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else None
