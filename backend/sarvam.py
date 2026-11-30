"""Async client for Sarvam: speech-to-text (saaras), translate (mayura),
text-to-speech (bulbul) and chat (sarvam-105b).

Field names follow the live API documentation:
  * /speech-to-text        multipart: file, model, language_code, mode, keyterms
  * /translate             JSON: input, source_language_code, target_language_code, model, mode
  * /text-to-speech        JSON: text, language_code, model, speaker, pace, pitch, ...
  * /text-to-speech/stream JSON, chunked audio back (starts playing before it ends)
  * /v1/chat/completions   OpenAI-compatible JSON

httpx is imported lazily so the pure-Python logic and tests run without it.
Every function raises SarvamError on failure; callers decide on a fallback.
"""
import asyncio
import base64
import hashlib
import json
import logging

from . import config
from .languages import sarvam_code

log = logging.getLogger("mivani.sarvam")

RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_TTS_CHARS = 1200
MAX_TRANSLATE_CHARS = 950          # mayura:v1 limit is 1000 characters


class SarvamError(Exception):
    pass


def _headers() -> dict:
    return {"api-subscription-key": config.SARVAM_API_KEY}


def _client(timeout: float | None = None):
    import httpx
    return httpx.AsyncClient(timeout=timeout or config.HTTP_TIMEOUT)


async def _post(path: str, timeout: float | None = None, **kwargs):
    if not config.has_sarvam():
        raise SarvamError("SARVAM_API_KEY is not set")
    try:
        async with _client(timeout) as client:
            return await client.post(config.SARVAM_BASE_URL + path, headers=_headers(), **kwargs)
    except Exception as exc:  # network, timeout, import
        log.warning("Sarvam request to %s failed: %s", path, exc)
        raise SarvamError(f"network problem ({exc.__class__.__name__})") from exc


async def _request(path: str, label: str, retries: int = 1, timeout: float | None = None, **kwargs):
    """POST with (by default) a single quick retry for a busy server.

    Fewer retries keep the conversation snappy: a second attempt only happens
    when Sarvam says 429/5xx, never for a bad request."""
    last = None
    for attempt in range(retries + 1):
        resp = await _post(path, timeout=timeout, **kwargs)
        if resp.status_code == 200:
            return resp
        last = resp
        if resp.status_code not in RETRY_STATUS:
            break
        if attempt < retries:
            await asyncio.sleep(0.5)
    detail = (last.text or "")[:180] if last is not None else "no response"
    log.warning("%s HTTP %s: %s", label, getattr(last, "status_code", "?"), detail)
    raise SarvamError(f"{label} failed (HTTP {getattr(last, 'status_code', '?')}): {detail}")


# ---------------- speech to text ----------------
async def speech_to_text(
    audio: bytes,
    lang_key: str,
    content_type: str = "audio/wav",
    mode: str = "transcribe",
    keyterms: list | None = None,
) -> str:
    """Transcribe audio. lang_key is one of our six keys, or 'en' for the doctor."""
    if not audio:
        raise SarvamError("no audio")
    code = sarvam_code(lang_key)
    data = {"model": config.SARVAM_STT_MODEL, "language_code": code, "mode": mode}
    if keyterms and config.SARVAM_STT_MODEL == "saaras:v4":
        data["keyterms"] = json.dumps(keyterms[:50], ensure_ascii=False)
    lean = {k: v for k, v in data.items() if k != "keyterms"}

    async def once(payload: dict, model: str) -> str:
        files = {"file": ("speech.wav", audio, content_type or "audio/wav")}
        resp = await _request("/speech-to-text", "STT", timeout=config.STT_TIMEOUT,
                              files=files, data=dict(payload, model=model))
        try:
            return (resp.json().get("transcript") or "").strip()
        except ValueError as exc:
            raise SarvamError(f"STT returned unreadable output: {exc}") from exc

    # Only fall through when the previous attempt actually failed. A request
    # that succeeds but hears nothing is a real (empty) answer, not an error.
    attempts = []
    if "keyterms" in data:
        attempts.append((data, config.SARVAM_STT_MODEL))
    attempts.append((lean, config.SARVAM_STT_MODEL))
    fallback = config.SARVAM_STT_FALLBACK_MODEL
    if fallback and fallback != config.SARVAM_STT_MODEL:
        attempts.append((lean, fallback))

    first_error = None
    for payload, model in attempts:
        try:
            return await once(payload, model)
        except SarvamError as exc:
            first_error = first_error or exc
            log.info("STT with %s failed, trying the next option: %s", model, exc)
    raise first_error or SarvamError("STT failed")


# ---------------- translate ----------------
def _split_for_translate(text: str, limit: int = MAX_TRANSLATE_CHARS) -> list:
    """Split on sentence ends so no request exceeds the model's character limit."""
    if len(text) <= limit:
        return [text]
    parts, buf = [], ""
    for piece in text.replace("\n", " ").split(". "):
        candidate = (buf + " " + piece).strip()
        if len(candidate) > limit and buf:
            parts.append(buf.strip())
            buf = piece
        else:
            buf = candidate
    if buf.strip():
        parts.append(buf.strip())
    return parts or [text[:limit]]


async def translate(text: str, source: str, target: str, mode: str | None = None) -> str:
    """Translate between our keys ('te', ...) and 'en'."""
    text = (text or "").strip()
    if not text:
        return ""
    src = sarvam_code(source)
    dst = sarvam_code(target)
    mode = mode or config.SARVAM_TRANSLATE_MODE

    async def run(piece: str, model: str, use_mode: bool) -> str:
        body = {
            "input": piece,
            "source_language_code": src,
            "target_language_code": dst,
            "model": model,
        }
        if use_mode and mode:
            body["mode"] = mode
        resp = await _request("/translate", "Translate", json=body)
        out = (resp.json().get("translated_text") or "").strip()
        if not out:
            raise SarvamError("Translate returned empty text")
        return out

    out_parts = []
    for piece in _split_for_translate(text):
        try:
            out_parts.append(await run(piece, config.SARVAM_TRANSLATE_MODEL, True))
        except SarvamError as first:
            model = config.SARVAM_TRANSLATE_MODEL
            try:                       # a model that only speaks "formal" drops the mode
                out_parts.append(await run(piece, model, False))
            except SarvamError:
                alt = config.SARVAM_TRANSLATE_FALLBACK_MODEL
                if not alt or alt == model:
                    raise first
                out_parts.append(await run(piece, alt, False))
    return " ".join(p for p in out_parts if p).strip()


# ---------------- text to speech ----------------
_TTS_CACHE: dict = {}
_TTS_ORDER: list = []
_TTS_MAX = 200


def _cache_key(text: str, lang_key: str, model: str, speaker: str) -> str:
    raw = f"{lang_key}|{model}|{speaker}|{config.SARVAM_TTS_PACE}|{text}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def cached_audio(text: str, lang_key: str):
    for model, speaker in config.voice_chain(lang_key):
        hit = _TTS_CACHE.get(_cache_key(text, lang_key, model, speaker))
        if hit:
            return hit
    return None


def _remember(key: str, audio: bytes) -> None:
    _TTS_CACHE[key] = audio
    _TTS_ORDER.append(key)
    while len(_TTS_ORDER) > _TTS_MAX:
        _TTS_CACHE.pop(_TTS_ORDER.pop(0), None)


def _tts_body(text: str, lang_key: str, model: str, speaker: str, stream: bool) -> dict:
    body = {
        "text": (text or "").strip()[:MAX_TTS_CHARS],
        "language_code": sarvam_code(lang_key),
        "model": model,
        "speaker": speaker,
        "pace": config.SARVAM_TTS_PACE,
        "pitch": config.SARVAM_TTS_PITCH,
        "loudness": config.SARVAM_TTS_LOUDNESS,
        "temperature": config.SARVAM_TTS_TEMPERATURE,
        "speech_sample_rate": config.SARVAM_TTS_SAMPLE_RATE,
        "output_audio_codec": "mp3" if stream else "mp3",
        "enable_preprocessing": True,
    }
    return body


async def tts_stream(text: str, lang_key: str):
    """Yield mp3 bytes as they arrive, so playback starts before synthesis ends.

    Tries the preferred voice, then the safe bulbul:v3 voice. A voice that the
    API rejects fails before the first byte, so switching is still possible.
    """
    text = (text or "").strip()
    if not text:
        raise SarvamError("empty text")
    hit = cached_audio(text, lang_key)
    if hit:
        yield hit
        return

    import httpx
    errors = []
    for model, speaker in config.voice_chain(lang_key):
        key = _cache_key(text, lang_key, model, speaker)
        buf = bytearray()
        started = False
        try:
            async with _client() as client:
                async with client.stream(
                    "POST", config.SARVAM_BASE_URL + "/text-to-speech/stream",
                    headers=_headers(), json=_tts_body(text, lang_key, model, speaker, True),
                ) as resp:
                    if resp.status_code != 200:
                        detail = (await resp.aread())[:160]
                        raise SarvamError(
                            f"TTS stream HTTP {resp.status_code}: {detail.decode('utf-8', 'ignore')}")
                    async for chunk in resp.aiter_bytes():
                        if not chunk:
                            continue
                        started = True
                        buf.extend(chunk)
                        yield chunk
            if buf:
                _remember(key, bytes(buf))
                return
            raise SarvamError("TTS returned no audio")
        except Exception as exc:  # noqa: BLE001 - any failure means: try the next voice
            if started:
                log.warning("TTS stream broke after %s bytes: %s", len(buf), exc)
                return                       # audio already playing; do not restart it
            errors.append(str(exc))
            log.info("TTS with %s/%s failed: %s", model, speaker, exc)
    raise SarvamError("; ".join(errors) or "TTS failed")


async def text_to_speech(text: str, lang_key: str) -> bytes:
    """Whole mp3 in one response (used by /api/tts POST and the voice test)."""
    text = (text or "").strip()
    if not text:
        raise SarvamError("empty text")
    hit = cached_audio(text, lang_key)
    if hit:
        return hit

    errors = []
    for model, speaker in config.voice_chain(lang_key):
        key = _cache_key(text, lang_key, model, speaker)
        try:
            resp = await _request("/text-to-speech", "TTS",
                                  json=_tts_body(text, lang_key, model, speaker, False))
            audios = resp.json().get("audios") or []
            if not audios:
                raise SarvamError("TTS returned no audio")
            audio = base64.b64decode("".join(audios))
            _remember(key, audio)
            return audio
        except SarvamError as exc:
            errors.append(str(exc))
            log.info("TTS with %s/%s failed: %s", model, speaker, exc)
    raise SarvamError("; ".join(errors) or "TTS failed")


# ---------------- chat (the report brain) ----------------
async def chat(system: str, user: str, max_tokens: int = 900, temperature: float = 0.2) -> str:
    """One completion from sarvam-105b. Returns the message text."""
    if not config.has_sarvam():
        raise SarvamError("SARVAM_API_KEY is not set")
    body = {
        "model": config.SARVAM_CHAT_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    try:
        resp = await _request(config.SARVAM_CHAT_URL, "Chat", timeout=config.HTTP_TIMEOUT, json=body)
    except SarvamError:
        raise
    try:
        data = resp.json()
        return (data["choices"][0]["message"]["content"] or "").strip()
    except Exception as exc:  # noqa: BLE001
        raise SarvamError(f"Chat returned unreadable output: {exc}") from exc
