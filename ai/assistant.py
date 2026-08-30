"""
Thin, provider-agnostic AI client.

Supports Gemini or OpenAI if an API key is configured via environment
variables. If AI_PROVIDER is 'none' (default) or no key is set, callers
should use the rule-based fallback in ai/insights.py instead — the app
must work fully without any API key.
"""
from __future__ import annotations

import os

from ai.prompts import SYSTEM_PROMPT


class AIUnavailableError(Exception):
    pass


def get_provider() -> str:
    return os.environ.get("AI_PROVIDER", "none").strip().lower()


def is_ai_configured() -> bool:
    provider = get_provider()
    if provider == "gemini":
        return bool(os.environ.get("GEMINI_API_KEY"))
    if provider == "openai":
        return bool(os.environ.get("OPENAI_API_KEY"))
    return False


def ask_ai(prompt: str, system_prompt: str = SYSTEM_PROMPT) -> str:
    """
    Sends a prompt to the configured provider. Raises AIUnavailableError if
    no provider is configured or the request fails, so callers can fall back
    to rule-based logic.
    """
    provider = get_provider()

    if provider == "gemini":
        return _ask_gemini(prompt, system_prompt)
    elif provider == "openai":
        return _ask_openai(prompt, system_prompt)
    else:
        raise AIUnavailableError("No AI provider configured (AI_PROVIDER=none).")


def _ask_gemini(prompt: str, system_prompt: str) -> str:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise AIUnavailableError("GEMINI_API_KEY is not set.")
    try:
        import requests
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-1.5-flash:generateContent?key={api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system_prompt}]},
        }
        resp = requests.post(url, json=payload, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        raise AIUnavailableError(f"Gemini request failed: {e}") from e


def _ask_openai(prompt: str, system_prompt: str) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise AIUnavailableError("OPENAI_API_KEY is not set.")
    try:
        import requests
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.4,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        raise AIUnavailableError(f"OpenAI request failed: {e}") from e
