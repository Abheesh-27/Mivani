"""The six supported patient languages, plus small script helpers."""

import re

LANGUAGES = {
    "te": {"code": "te-IN", "english": "Telugu",    "native": "తెలుగు",   "speaker": "neha"},
    "ta": {"code": "ta-IN", "english": "Tamil",     "native": "தமிழ்",     "speaker": "ishita"},
    "or": {"code": "od-IN", "english": "Odia",      "native": "ଓଡ଼ିଆ",    "speaker": "ritu"},
    "mr": {"code": "mr-IN", "english": "Marathi",   "native": "मराठी",     "speaker": "priya"},
    "ml": {"code": "ml-IN", "english": "Malayalam", "native": "മലയാളം",   "speaker": "pooja"},
    "kn": {"code": "kn-IN", "english": "Kannada",   "native": "ಕನ್ನಡ",     "speaker": "neha"},
}

# Unicode blocks, used to check that a translation really came back in the
# patient's script instead of staying in English.
_SCRIPT_RANGE = {
    "te": (0x0C00, 0x0C7F),
    "ta": (0x0B80, 0x0BFF),
    "or": (0x0B00, 0x0B7F),
    "mr": (0x0900, 0x097F),
    "ml": (0x0D00, 0x0D7F),
    "kn": (0x0C80, 0x0CFF),
}


def is_supported(key: str) -> bool:
    return key in LANGUAGES


def sarvam_code(key: str) -> str:
    return "en-IN" if key == "en" else LANGUAGES[key]["code"]


def english_name(key: str) -> str:
    return "English" if key == "en" else LANGUAGES[key]["english"]


def native_name(key: str) -> str:
    return LANGUAGES[key]["native"] if key in LANGUAGES else "English"


def script_ratio(text: str, lang: str) -> float:
    """Share of letters in `text` that belong to the script of `lang`.

    1.0 means every letter is native script. Used to catch a translation that
    silently came back in English.
    """
    span = _SCRIPT_RANGE.get(lang)
    if not span or not text:
        return 1.0
    lo, hi = span
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 1.0
    native = sum(1 for ch in letters if lo <= ord(ch) <= hi)
    return native / len(letters)


def has_native_script(text: str, lang: str, minimum: float = 0.55) -> bool:
    return script_ratio(text, lang) >= minimum


def strip_control(text: str) -> str:
    """Remove zero-width and bidi control characters that some models emit."""
    return re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", text or "").strip()
