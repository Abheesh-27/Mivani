"""Gemini (optional) as a second brain for the doctor's report.

Sarvam's own sarvam-105b model does this job by default; Gemini is only used if
GEMINI_API_KEY is set and Sarvam chat is unavailable or explicitly preferred.
The model only RE-ORGANISES what the doctor said. It must never invent advice.
"""
import asyncio
import json
import logging

from . import config


log = logging.getLogger("mivani.gemini")


class GeminiError(Exception):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


RETRY_STATUS = {429, 500, 502, 503, 504}


async def _call(model: str, system: str, user_text: str) -> dict:
    if not config.has_gemini():
        raise GeminiError("GEMINI_API_KEY is not set")
    url = f"{config.GEMINI_BASE_URL}/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.15},
    }
    try:
        import httpx
        async with httpx.AsyncClient(timeout=min(config.HTTP_TIMEOUT, 20)) as client:
            resp = await client.post(url, json=body, headers={"x-goog-api-key": config.GEMINI_API_KEY})
    except Exception as exc:  # network, timeout
        log.warning("Gemini request failed (%s): %s", model, exc)
        raise GeminiError(f"Gemini request failed: {exc}", retryable=True) from exc
    if resp.status_code != 200:
        log.warning("Gemini %s HTTP %s: %s", model, resp.status_code, resp.text[:300])
        raise GeminiError(f"Gemini HTTP {resp.status_code} ({model})",
                          retryable=resp.status_code in RETRY_STATUS)
    try:
        return json.loads(resp.json()["candidates"][0]["content"]["parts"][0]["text"])
    except Exception as exc:  # noqa: BLE001
        raise GeminiError(f"Gemini returned unreadable output: {exc}", retryable=True) from exc


async def generate_json(system: str, user_text: str) -> dict:
    """Try the main model twice, then the lighter fallback model."""
    plan = [(config.GEMINI_MODEL, 2)]
    if config.GEMINI_FALLBACK_MODEL and config.GEMINI_FALLBACK_MODEL != config.GEMINI_MODEL:
        plan.append((config.GEMINI_FALLBACK_MODEL, 1))
    last = None
    for model, attempts in plan:
        for i in range(attempts):
            try:
                return await _call(model, system, user_text)
            except GeminiError as exc:
                last = exc
                if not exc.retryable:
                    raise
                if i < attempts - 1:
                    await asyncio.sleep(0.6)
    raise last or GeminiError("Gemini failed")


async def translate(text: str, src: str, dst: str) -> str:
    prompt = (
        'Translate the text from {src} to {dst}. Return JSON only: {{"translation": string}}. '
        "Use simple, warm, everyday words that a village patient aged 30-60 understands, the way a kind nurse "
        "would say it out loud. Be faithful: do not add, remove or explain anything. "
        "Keep medicine names and numbers exactly. Write numbers as digits. "
        "Write the result only in the {dst} script."
    ).format(src=src, dst=dst)
    out = await generate_json(prompt, text)
    t = str(out.get("translation", "")).strip() if isinstance(out, dict) else ""
    if not t:
        raise GeminiError("Gemini returned an empty translation")
    return t
