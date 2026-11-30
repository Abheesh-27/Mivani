"""Receptionist intake and the offline (no-LLM) fallbacks.

Everything here is plain Python. No API key is needed, so the app stays usable
with Sarvam alone; the model only improves the wording of the doctor's report.
"""
import re

from . import config

QUESTION_KEYS = list(config.QUESTIONS)
STEP_COUNT = len(QUESTION_KEYS)


def question_en(key: str) -> str:
    return config.QUESTION_EN.get(key, key)


def is_skippable(key: str) -> bool:
    return key in config.SKIPPABLE


# ---------------- answer normalisers ----------------
_NUM_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100,
}
_TENS = {"twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"}


def parse_age(text: str) -> str:
    """'thirty five years' / '35' / '35 years old' -> '35'. Unclear -> ''."""
    t = (text or "").lower()
    digits = re.findall(r"\b(\d{1,3})\b", t)
    if digits:
        for d in digits:
            value = int(d)
            if 0 < value < 120:
                return str(value)
    words = re.findall(r"[a-z]+", t)
    total = 0
    current = 0
    found = False
    for w in words:
        if w in _TENS:
            current += _NUM_WORDS[w]
            found = True
        elif w in _NUM_WORDS:
            n = _NUM_WORDS[w]
            if n == 100:
                current = max(current, 1) * 100
            else:
                current += n
            found = True
        elif w in ("and", "years", "year", "old", "yrs"):
            continue
        else:
            if found:
                total += current
                current = 0
                found = False
    total += current
    return str(total) if 0 < total < 120 else ""


_MALE = ("male", "man", "boy", "gentleman", "husband", "पुरुष", "पुरूष", "మగ", "పురుష",
         "ஆண்", "ପୁରୁଷ", "ಪುರುಷ", "പുരുഷ")
_FEMALE = ("female", "woman", "lady", "girl", "wife", "स्त्री", "महिला", "స్త్రీ", "మహిళ",
           "பெண்", "ମହିଳା", "ಮಹಿಳೆ", "സ്ത്രീ")


def parse_gender(text: str) -> str:
    t = (text or "").lower()
    for word in _FEMALE:
        if word in t:
            return "Female"
    for word in _MALE:
        if word in t:
            return "Male"
    return ""


_NAME_PREFIX = re.compile(
    r"^(?:my\s+name\s+is|my\s+name'?s|i\s+am|i'm|this\s+is|name\s+is|it\s+is|call\s+me)\s+",
    re.IGNORECASE,
)


def clean_name(english: str, native: str) -> tuple:
    """Return (display name in native script, English spelling)."""
    native_text = (native or "").strip().strip(". ")
    english_text = _NAME_PREFIX.sub("", (english or "").strip().strip(". ")).strip()
    english_text = re.split(r"[.,;!?]", english_text)[0].strip()
    if len(english_text.split()) > 4:
        english_text = " ".join(english_text.split()[:4])
    if not native_text:
        native_text = english_text
    if not english_text:
        english_text = native_text
    return native_text, english_text


_DURATION_UNIT = r"(?:day|days|week|weeks|month|months|year|years|hour|hours)"


def parse_duration(text: str) -> str:
    """'3 days' stays; 'three days' becomes 'For 3 days'; a bare number gets 'days'."""
    t = (text or "").strip().rstrip(".")
    if not t:
        return ""
    # Speech recognition often returns number words; the doctor's file wants digits.
    t = re.sub(r"\b(" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")\b",
               lambda m: str(_NUM_WORDS[m.group(1).lower()]), t, flags=re.I)
    if re.fullmatch(r"\d{1,3}", t):
        return f"For {t} days"
    if re.fullmatch(r"\d{1,3}\s*" + _DURATION_UNIT, t, re.I):
        return "For " + t
    return t[:1].upper() + t[1:]


# ---------------- doctor speech -> structured report (no LLM) ----------------
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")


def split_sentences(text: str, limit: int = 12) -> list:
    parts = _SENTENCE_SPLIT.split((text or "").strip())
    out = []
    for part in parts:
        clean = " ".join(part.split()).strip(" -")
        if clean:
            out.append(clean[:1].upper() + clean[1:])
    return out[:limit]


_DOSE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|ml|gm|g|iu|units?|milligrams?|micrograms?|"
    r"millilitres?|milliliters?|grams?)\b",
    re.I,
)
_DOSE_UNITS = {"milligram": "mg", "milligrams": "mg", "microgram": "mcg", "micrograms": "mcg",
               "millilitre": "ml", "millilitres": "ml", "milliliter": "ml", "milliliters": "ml",
               "gram": "g", "grams": "g", "gm": "g"}
_FREQ = re.compile(
    r"\b(once|twice|thrice|one|two|three|four|1|2|3|4)\s*(?:times?|time)?\s*(?:a|per|every)\s*day\b",
    re.I,
)
_EVERY_HOURS = re.compile(r"\bevery\s*(\d{1,2})\s*hours?\b", re.I)
_DAYS = re.compile(r"\bfor\s*(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|"
                   r"fourteen|fifteen|twenty-one)\s*(days?|weeks?|months?)\b", re.I)
_WHEN_PHRASES = (
    "after breakfast, lunch and dinner", "after breakfast lunch and dinner",
    "after food", "after meals", "after meal", "after eating", "after breakfast",
    "after lunch", "after dinner", "before food", "before meals", "before meal",
    "before eating", "empty stomach", "at night", "at bedtime", "in the morning",
    "in the evening", "with food", "with water",
)
_MED_HINT = re.compile(r"\b(tablet|capsule|syrup|injection|drops?|ointment|cream|sachet)\b", re.I)
_NOT_A_NAME = {
    "take", "give", "use", "apply", "drink", "eat", "the", "a", "an", "and", "with", "for",
    "after", "before", "please", "also", "then", "you", "he", "she", "it", "this", "that",
    "tablet", "capsule", "syrup", "twice", "once", "thrice", "daily", "morning", "night",
}

_NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
                 "seven": "7", "eight": "8", "nine": "9", "ten": "10", "once": "1",
                 "twice": "2", "thrice": "3"}


_NUMBER_SEQ = re.compile(
    r"\b(?:(?:" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r"|hundred|thousand)\s+){0,3}"
    r"(?:" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r"|hundred|thousand)\b",
    re.I,
)


def spoken_numbers(text: str) -> str:
    """'five hundred milligrams three times a day' -> '500 milligrams 3 times a day'.

    Doctors say numbers; speech recognition often writes them as words. The
    parsers below only understand digits, so normalise before matching.
    """
    def convert(match):
        total, current = 0, 0
        for word in match.group(0).lower().split():
            if word == "hundred":
                current = (current or 1) * 100
            elif word == "thousand":
                current = (current or 1) * 1000
            elif word in _NUM_WORDS:
                current += _NUM_WORDS[word]
        total += current
        return str(total) if 0 < total < 100000 else match.group(0)

    return _NUMBER_SEQ.sub(convert, text or "")


def _times_per_day(sentence: str) -> str:
    m = _FREQ.search(sentence)
    if m:
        token = m.group(1).lower()
        return _NUMBER_WORDS.get(token, token)
    m = _EVERY_HOURS.search(sentence)
    if m:
        hours = int(m.group(1))
        if hours and 24 % hours == 0:
            return str(24 // hours)
    return ""


def _when(sentence: str) -> str:
    low = sentence.lower()
    for phrase in _WHEN_PHRASES:
        if phrase in low:
            return phrase[:1].upper() + phrase[1:]
    return ""


def _medicine_name(sentence: str, dose_match) -> str:
    """The word right before the dose, or a capitalised word with a medicine hint."""
    if dose_match:
        before = sentence[: dose_match.start()].strip(" ,.")
        words = re.findall(r"[A-Za-z][A-Za-z\-]{2,}", before)
        while words and words[-1].lower() in _NOT_A_NAME:
            words.pop()
        if words:
            return words[-1][:1].upper() + words[-1][1:]
    if _MED_HINT.search(sentence):
        words = re.findall(r"\b[A-Z][A-Za-z\-]{2,}\b", sentence)
        for word in words:
            if word.lower() not in _NOT_A_NAME:
                return word
    return ""


def extract_medicine(sentence: str) -> dict | None:
    spoken = spoken_numbers(sentence)
    dose = _DOSE.search(spoken)
    name = _medicine_name(spoken, dose)
    if not name:
        return None
    times = _times_per_day(spoken)
    days_match = _DAYS.search(spoken)
    days = ""
    if days_match:
        token, unit = days_match.group(1).lower(), days_match.group(2).lower()
        number = _NUMBER_WORDS.get(token, token)
        # "3 days" reads better as just "3" under a "Days" column.
        days = number if unit.startswith("day") else f"{number} {unit}"
    when = _when(spoken)
    if not (dose or times or days or when):
        return None
    dose_text = ""
    if dose:
        unit = dose.group(2).lower()
        dose_text = f"{dose.group(1)} {_DOSE_UNITS.get(unit, unit)}"
    return {
        "name": name,
        "dose": dose_text,
        "times_per_day": times,
        "when": when,
        "days": days,
    }


_FOLLOW_HINTS = ("come back", "return", "follow up", "follow-up", "review after",
                 "if the fever", "if it gets worse", "if pain", "consult")


def structure_offline(transcript: str) -> dict:
    """Turn the doctor's English into the same shape the model returns.

    Deliberately conservative: it never invents a medicine, dose or number.
    """
    sentences = split_sentences(transcript)
    medicines, advice, follow_up = [], [], ""
    for sentence in sentences:
        med = extract_medicine(sentence)
        if med:
            medicines.append(med)
        low = sentence.lower()
        if not follow_up and any(hint in low for hint in _FOLLOW_HINTS):
            follow_up = sentence
        else:
            advice.append(sentence)
    if not follow_up and len(advice) > 1 and any(h in advice[-1].lower() for h in _FOLLOW_HINTS):
        follow_up = advice.pop()
    seen = set()
    medicines = [m for m in medicines if not (m["name"].lower() in seen or seen.add(m["name"].lower()))]
    advice = advice[:12]
    summary = " ".join(sentences[:2])[:220]
    return {
        "summary": summary,
        "advice": advice,
        "medicines": medicines[:10],
        "follow_up": follow_up,
        "explain": explain_offline(advice, follow_up),
    }


def explain_offline(advice: list, follow_up: str = "") -> str:
    """A short, kind paragraph built from the advice lines themselves."""
    lines = []
    for line in advice[:6]:
        text = (line or "").strip().rstrip(".")
        if text:
            lines.append(text[:1].upper() + text[1:] + ".")
    if not lines:
        return ""
    text = " ".join(lines)
    follow_up = (follow_up or "").strip()
    if follow_up:
        text += " " + follow_up
        if not text.endswith((".", "!", "?")):
            text += "."
    return text


# ---------------- report from the five answers ----------------
def build_report(profile: dict) -> dict:
    problem = (profile.get("problem") or "").strip().rstrip(".")
    duration = (profile.get("duration") or "").strip()
    if problem:
        problem = problem[:1].upper() + problem[1:]
    return {
        "name": profile.get("name") or "",
        "name_native": profile.get("name_native") or "",
        "age": profile.get("age") or "",
        "gender": profile.get("gender") or "",
        "problem": problem,
        "duration": parse_duration(duration),
    }
