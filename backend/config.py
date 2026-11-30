"""Settings read from environment variables. No key is ever stored in code.

ONE key runs the whole app: SARVAM_API_KEY covers speech in (saaras), translation
(mayura / sarvam-translate), speech out (bulbul) and the report analysis
(sarvam-105b). GEMINI_API_KEY is optional and only ever used as a second choice.
"""
import os
from pathlib import Path

try:  # optional: load a local .env file if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:  # pragma: no cover - dotenv is optional
    pass


def _get(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def _num(name: str, default: float) -> float:
    try:
        return float(_get(name) or default)
    except ValueError:
        return default


SARVAM_API_KEY = _get("SARVAM_API_KEY")
GEMINI_API_KEY = _get("GEMINI_API_KEY")          # optional, never required
SARVAM_BASE_URL = _get("SARVAM_BASE_URL", "https://api.sarvam.ai")

# ---------------- speech in ----------------
# saaras:v4 is the current model; saaras:v3 is the automatic fallback.
SARVAM_STT_MODEL = _get("SARVAM_STT_MODEL", "saaras:v4")
SARVAM_STT_FALLBACK_MODEL = _get("SARVAM_STT_FALLBACK_MODEL", "saaras:v3")
STT_TIMEOUT = _num("STT_TIMEOUT", 20)

# ---------------- speech out ----------------
# bulbul:v4-flash is the newest and fastest model. It has dedicated voices for
# Telugu only (of our six); Malayalam and Odia exist on bulbul:v3 only. Each
# language therefore lists its preferred voice first and a safe v3 voice second.
SARVAM_TTS_MODEL = _get("SARVAM_TTS_MODEL")               # empty = per-language table
SARVAM_TTS_SPEAKER = _get("SARVAM_TTS_SPEAKER")           # force one voice for all
SARVAM_TTS_PACE = _num("SARVAM_TTS_PACE", 0.95)           # 0.5 - 2.0; <1 is calmer
SARVAM_TTS_PITCH = _num("SARVAM_TTS_PITCH", 0.03)         # -0.5 - 0.5; slightly warmer
SARVAM_TTS_LOUDNESS = _num("SARVAM_TTS_LOUDNESS", 1.0)    # 0.1 - 2.5
SARVAM_TTS_TEMPERATURE = _num("SARVAM_TTS_TEMPERATURE", 0.55)  # 0.01 - 1.0, more human
SARVAM_TTS_SAMPLE_RATE = int(_num("SARVAM_TTS_SAMPLE_RATE", 22050))

# (model, speaker) in priority order per language. A wrong pair is rejected by
# Sarvam, so the next entry is simply tried.
VOICES = {
    "te": [("bulbul:v4-flash", "kavitha_te_conversation"), ("bulbul:v3", "neha")],
    "ta": [("bulbul:v3", "ishita")],
    "kn": [("bulbul:v3", "neha")],
    "mr": [("bulbul:v3", "priya")],
    "ml": [("bulbul:v3", "pooja")],
    "or": [("bulbul:v3", "ritu")],
    "en": [("bulbul:v3", "ishita")],
}
DEFAULT_SPEAKERS = {k: v[-1][1] for k, v in VOICES.items()}

# ---------------- translation ----------------
SARVAM_TRANSLATE_MODEL = _get("SARVAM_TRANSLATE_MODEL", "mayura:v1")
SARVAM_TRANSLATE_FALLBACK_MODEL = _get("SARVAM_TRANSLATE_FALLBACK_MODEL", "sarvam-translate:v1")
SARVAM_TRANSLATE_MODE = _get("SARVAM_TRANSLATE_MODE", "modern-colloquial")

# ---------------- the report "brain" ----------------
# Sarvam's own chat model turns the doctor's speech into a structured report.
# The conversations variant is tuned for voice agents and has reasoning off, so
# it answers in about a second. Gemini is used instead only if it is configured.
SARVAM_CHAT_MODEL = _get("SARVAM_CHAT_MODEL", "sarvam-105b-conversations")
SARVAM_CHAT_URL = _get("SARVAM_CHAT_URL", "/v1/chat/completions")
LLM_PROVIDER = _get("LLM_PROVIDER", "auto").lower()       # auto | sarvam | gemini | offline

GEMINI_MODEL = _get("GEMINI_MODEL", "gemini-flash-latest")
GEMINI_FALLBACK_MODEL = _get("GEMINI_FALLBACK_MODEL", "gemini-flash-lite-latest")
GEMINI_BASE_URL = _get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")

HTTP_TIMEOUT = _num("HTTP_TIMEOUT", 25)
ALLOW_DEMO_FALLBACK = _get("ALLOW_DEMO_FALLBACK").lower() in ("1", "true", "yes")
FRONTEND_DIR = Path(_get("FRONTEND_DIR") or Path(__file__).resolve().parent.parent / "frontend")

# ---------------- the receptionist script ----------------
QUESTIONS = ["name", "age", "gender", "problem", "duration"]
QUESTION_EN = {
    "name": "What is your name?",
    "age": "How old are you?",
    "gender": "Are you male or female?",
    "problem": "Please tell me what your problem is.",
    "duration": "For how many days have you had this problem?",
}
SKIPPABLE = {"name", "age", "gender"}


def has_sarvam() -> bool:
    return bool(SARVAM_API_KEY)


def has_gemini() -> bool:
    return bool(GEMINI_API_KEY)


def llm_provider() -> str:
    """Which model writes the doctor's report. 'offline' = plain rules, no key."""
    if LLM_PROVIDER == "offline":
        return "offline"
    if LLM_PROVIDER == "gemini":
        return "gemini" if has_gemini() else "offline"
    if LLM_PROVIDER == "sarvam":
        return "sarvam" if has_sarvam() else "offline"
    if has_sarvam():          # auto: Sarvam first, it is already paid for
        return "sarvam"
    if has_gemini():
        return "gemini"
    return "offline"


def mode() -> str:
    """'live' as soon as Sarvam is configured."""
    return "live" if has_sarvam() else "demo"


def demo_fallback_allowed() -> bool:
    """Sample data may replace a failed live call ONLY with no Sarvam key."""
    return (not has_sarvam()) or ALLOW_DEMO_FALLBACK


def voice_chain(lang: str) -> list:
    """[(model, speaker)] to try, in order."""
    if SARVAM_TTS_SPEAKER:
        return [(SARVAM_TTS_MODEL or "bulbul:v3", SARVAM_TTS_SPEAKER)]
    chain = list(VOICES.get(lang, VOICES["en"]))
    if SARVAM_TTS_MODEL:
        chain = [(SARVAM_TTS_MODEL, spk) for _m, spk in chain]
    return chain
