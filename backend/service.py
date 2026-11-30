"""All app logic, with no web-framework code, so it can be tested on its own.

Flow (a clinic receptionist):
  language -> name -> age -> gender -> problem -> duration -> doctor -> report -> patient.

Rules enforced here:
  * The patient never sees the advice until the doctor submits it (patient_view).
  * The app never diagnoses: the model only re-organises the doctor's words.
  * With a real API key, a failed live call is shown as an ERROR. Sample data is
    never silently substituted for a real patient or a real doctor.
  * Sarvam alone is enough (speech in, translate, speech out, report analysis).
    Gemini is optional and only used as a second choice.
"""

import asyncio
import logging
import struct
import time
import uuid

from . import config, demo_data, intake, llm, sarvam
from .languages import (
    LANGUAGES,
    english_name,
    has_native_script,
    is_supported,
    strip_control,
)

log = logging.getLogger("mivani")
SESSIONS: dict = {}
_LATEST = {"id": None}


class ServiceError(Exception):
    """Bad input from the client. `status` is the HTTP status to return."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ---------- helpers ----------
def _get(sid: str) -> dict:
    s = SESSIONS.get(sid)
    if not s:
        raise ServiceError("Session not found. Please choose your language again.", 404)
    return s


def _s(value) -> str:
    return strip_control(str(value)) if value is not None else ""


def _capitalise(text: str) -> str:
    text = _s(text)
    return text[:1].upper() + text[1:]


def split_sentences(text: str) -> list:
    return intake.split_sentences(text)


def public_session(s: dict) -> dict:
    """What the DOCTOR screen may see."""
    return {
        "id": s["id"],
        "language": s["language"],
        "language_name": english_name(s["language"]),
        "status": s["status"],
        "step": s["step"],
        "total": intake.STEP_COUNT,
        "profile": s.get("profile") or {},
        "report": s.get("report"),
        "originals": s.get("originals") or [],
        "demo": s["demo"],
        "created": s["created"],
        "has_draft": bool(s.get("draft")),
        "draft": s.get("draft"),
        "transcript": s.get("doctor_transcript") or "",
    }


def _summary(s: dict) -> dict:
    p = s.get("profile") or {}
    return {
        "id": s["id"],
        "language": s["language"],
        "language_name": english_name(s["language"]),
        "status": s["status"],
        "name": p.get("name") or p.get("name_native") or "",
        "name_native": p.get("name_native") or "",
        "age": p.get("age") or "",
        "gender": p.get("gender") or "",
        "problem": p.get("problem") or "",
        "created": s["created"],
        "demo": s["demo"],
    }


# ---------- translation with verification ----------
async def translate_text(
    text: str, source: str, target: str, provider: str | None = None
) -> str:
    """Translate, using `provider` first (or the configured order). Raises RuntimeError."""
    if not _s(text):
        return ""
    names = {"en": "English", **{k: v["english"] for k, v in LANGUAGES.items()}}
    order = [provider] if provider else ["sarvam", "gemini"]
    reasons = []
    for name in order:
        try:
            if name == "sarvam" and config.has_sarvam():
                return await sarvam.translate(text, source, target)
            if name == "gemini" and config.has_gemini():
                from . import gemini as gemini_mod

                return await gemini_mod.translate(text, names[source], names[target])
        except Exception as exc:  # noqa: BLE001 - try the other provider
            reasons.append(f"{name}: {exc}")
    raise RuntimeError("; ".join(reasons) or "no translation service has an API key")


async def _translate_line(text: str, lang: str) -> tuple:
    """Return (text in the patient's language, translated?, reason).

    A translation that comes back in Latin script is treated as a failure and the
    other provider is tried; otherwise English would appear under native labels.
    """
    if not _s(text):
        return "", True, ""
    reasons = []
    for provider in ("sarvam", "gemini"):
        if not (config.has_sarvam() if provider == "sarvam" else config.has_gemini()):
            continue
        try:
            out = await translate_text(text, "en", lang, provider=provider)
        except RuntimeError as exc:
            reasons.append(str(exc))
            continue
        if has_native_script(out, lang, 0.4):
            return out, True, ""
        reasons.append(f"{provider} returned text in the wrong script")
    known = demo_data.DEMO_TRANSLATIONS.get(lang, {}).get(text)
    if known:
        return known, True, ""
    return text, False, "; ".join(reasons) or "translation unavailable"


# ---------- patient side ----------
def create_session(language: str) -> dict:
    if not is_supported(language):
        raise ServiceError("Unsupported language")
    sid = uuid.uuid4().hex[:12]
    SESSIONS[sid] = {
        "id": sid,
        "language": language,
        "status": "intake",
        "demo": False,
        "created": time.time(),
        "step": 0,
        "answers": [None] * intake.STEP_COUNT,
        "profile": {},
        "report": None,
        "originals": None,
        "doctor_transcript": "",
        "draft": None,
        "submitted": None,
    }
    return {
        "id": sid,
        "mode": config.mode(),
        "gemini": config.has_gemini(),
        "brain": config.llm_provider(),
        "steps": intake.QUESTION_KEYS,
        "total": intake.STEP_COUNT,
    }


def _normalise(key: str, native: str, english: str) -> dict:
    """Turn one raw answer into the field the doctor sees.

    The English text is preferred, but a number, a gender word or a duration is
    read straight from the patient's own words when the translation failed, so a
    missing translation never turns "34" into "Translation unavailable".
    """
    english = _s(english)
    native = _s(native)
    source = english or native
    out = {"native": native, "english": english, "translated": bool(english)}
    if key == "name":
        native_name, english_name_text = intake.clean_name(english, native)
        out.update(
            name_native=native_name,
            value=english_name_text or native_name or "Translation unavailable",
        )
    elif key == "age":
        out["value"] = intake.parse_age(source) or (
            _capitalise(english) if english else "Translation unavailable"
        )
    elif key == "gender":
        out["value"] = intake.parse_gender(source) or (
            _capitalise(english) if english else "Translation unavailable"
        )
    elif key == "duration":
        readable = bool(source) and (
            source.isascii() or any(ch.isdigit() for ch in source)
        )
        out["value"] = (
            intake.parse_duration(source) if readable else "Translation unavailable"
        )
    else:
        out["value"] = _capitalise(english) if english else "Translation unavailable"
    return out


# Q&A that need no translation: the answer is read straight from the patient's
# own words. Skipping the round trip is the single biggest speed-up in intake.
_NO_TRANSLATE = set()


def _needs_translation(text: str, lang: str) -> bool:
    """Only text in the patient's script has to be translated.

    "34", "3 days" and "Abheesh" are the same in every language, so they are kept
    as they are instead of being sent off and coming back as an error.
    """
    if not text or lang == "en":
        return False
    if not any(ch.isalpha() for ch in text):
        return False
    return has_native_script(text, lang, 0.3)


async def record_answer(
    sid: str, index: int, audio: bytes | None, content_type: str = "audio/wav"
) -> dict:
    s = _get(sid)
    if index not in range(intake.STEP_COUNT):
        raise ServiceError(f"Question index must be 0 to {intake.STEP_COUNT - 1}")
    key = intake.QUESTION_KEYS[index]
    lang = s["language"]
    native = english = None
    reason = "no audio was received" if not audio else "no Sarvam API key"
    translated = True

    if audio and config.has_sarvam():
        try:
            native = strip_control(
                await sarvam.speech_to_text(
                    audio,
                    lang,
                    content_type,
                    mode="transcribe",
                    keyterms=_KEYTERMS.get(lang)
                    if key in ("problem", "duration")
                    else None,
                )
            )
        except sarvam.SarvamError as exc:
            reason = str(exc)
        else:
            if not native:  # the service worked but heard nothing: ask again
                return {
                    "ok": False,
                    "retry": True,
                    "demo": s["demo"],
                    "reason": "empty",
                    "message": "I could not hear that. Please tap the mic and say it again.",
                }
            if lang == "en" or key in _NO_TRANSLATE:
                english = native if lang == "en" else ""
            elif not _needs_translation(native, lang):
                english = native  # digits or a name: nothing to translate
            else:
                try:
                    english = strip_control(await translate_text(native, lang, "en"))
                except RuntimeError as exc:
                    translated = False
                    reason = f"translation failed: {exc}"
                    log.warning("Intake translation failed (%s): %s", key, exc)

    if not native:
        if not config.demo_fallback_allowed():
            log.warning("Patient answer failed: %s", reason)
            return {
                "ok": False,
                "demo": s["demo"],
                "reason": "error",
                "error": f"Could not process the speech ({reason}). Please try again.",
            }
        native = demo_data.SAMPLE_PATIENT[lang][index]
        english = demo_data.SAMPLE_PATIENT_EN[index]
        s["demo"] = True

    answer = _normalise(key, native, english or "")
    answer["translated"] = translated
    s["answers"][index] = answer
    s["profile"][key] = answer["value"]
    if key == "name":
        s["profile"]["name_native"] = answer.get("name_native") or answer["native"]
    s["step"] = max(s["step"], index + 1)

    done = bool(s["answers"][3] and s["answers"][4])
    return {
        "ok": True,
        "key": key,
        "transcript": native,
        "english": answer["value"],
        "value": answer["value"],
        "translated": translated,
        "demo": s["demo"],
        "step": s["step"],
        "total": intake.STEP_COUNT,
        "done": bool(done),
    }


def _store_answer(
    s: dict, index: int, native: str, english: str, translated: bool = True
) -> dict:
    """Save one normalised answer and return what the browser needs."""
    key = intake.QUESTION_KEYS[index]
    answer = _normalise(key, native, english)
    answer["translated"] = translated
    s["answers"][index] = answer
    s["profile"][key] = answer["value"]
    if key == "name":
        s["profile"]["name_native"] = answer.get("name_native") or answer["native"]
    s["step"] = max(s["step"], index + 1)
    done = bool(s["answers"][3] and s["answers"][4])
    return {
        "ok": True,
        "key": key,
        "transcript": native,
        "english": answer["value"],
        "value": answer["value"],
        "translated": translated,
        "demo": s["demo"],
        "step": s["step"],
        "total": intake.STEP_COUNT,
        "done": done,
    }


async def record_text(sid: str, index: int, text: str) -> dict:
    """Typed answer: a helper can type in the patient's script (or in English)."""
    s = _get(sid)
    if index not in range(intake.STEP_COUNT):
        raise ServiceError("Bad question index")
    text = _s(text)
    if not text:
        raise ServiceError("Please type an answer first")
    lang = s["language"]
    key = intake.QUESTION_KEYS[index]
    native, english, translated = text, text, True
    if key not in _NO_TRANSLATE and _needs_translation(text, lang):
        try:
            english = strip_control(await translate_text(text, lang, "en"))
        except RuntimeError:
            english, translated = "", False
    return _store_answer(s, index, native, english, translated)


def doctor_session(sid: str) -> dict:
    return public_session(_get(sid))


def skip_answer(sid: str, index: int) -> dict:
    """Name, age and gender can be skipped: the queue must keep moving."""
    s = _get(sid)
    if index not in range(intake.STEP_COUNT):
        raise ServiceError("Bad question index")
    key = intake.QUESTION_KEYS[index]
    if not intake.is_skippable(key):
        raise ServiceError("This question cannot be skipped")
    s["answers"][index] = {
        "native": "",
        "english": "",
        "value": "",
        "translated": True,
        "skipped": True,
    }
    s["step"] = max(s["step"], index + 1)
    return {"ok": True, "step": s["step"], "total": intake.STEP_COUNT}


async def _ensure_english(s: dict) -> None:
    """The doctor reads English. Retry any answer whose translation failed earlier."""
    lang = s["language"]
    if lang == "en":
        return

    async def fix(i: int, a: dict):
        key = intake.QUESTION_KEYS[i]
        try:
            english = strip_control(await translate_text(a["native"], lang, "en"))
        except Exception as exc:  # noqa: BLE001 - keep what we have, the doctor can open the original
            log.info("English retry failed (%s): %s", key, exc)
            return
        if english:
            fixed = _normalise(key, a["native"], english)
            fixed["translated"] = True
            s["answers"][i] = fixed
            s["profile"][key] = fixed["value"]
            if key == "name":
                s["profile"]["name_native"] = (
                    fixed.get("name_native") or fixed["native"]
                )

    jobs = []
    for i, a in enumerate(s["answers"]):
        if not a or a.get("skipped") or not _s(a.get("native")):
            continue
        if a.get("value") == "Translation unavailable" or not a.get("translated", True):
            jobs.append(fix(i, a))
    if jobs:
        await asyncio.gather(*jobs)


async def finish_session(sid: str) -> dict:
    s = _get(sid)
    if not s["answers"][3] or not s["answers"][4]:
        raise ServiceError("The problem and its duration are needed first")
    await _ensure_english(s)
    profile = dict(s["profile"])
    report = intake.build_report(profile)
    if not s["demo"] and config.llm_provider() != "offline":
        try:
            polished = await asyncio.wait_for(
                llm.polish_intake(s["answers"], english_name(s["language"])), timeout=18
            )
            if _s(polished.get("problem")):
                report["problem"] = _s(polished["problem"])
            if _s(polished.get("duration")):
                report["duration"] = _s(polished["duration"])
        except Exception as exc:  # noqa: BLE001 - the plain translation is already good
            log.info("Intake polish skipped: %s", exc)
    s["report"] = report
    s["profile"] = {
        **profile,
        "problem": report["problem"],
        "duration": report["duration"],
    }
    s["originals"] = [
        {
            "key": intake.QUESTION_KEYS[i],
            "question_en": intake.question_en(intake.QUESTION_KEYS[i]),
            "native": a.get("native", ""),
            "english": a.get("english", "") or a.get("value", ""),
            "value": a.get("value", ""),
            "skipped": bool(a.get("skipped")),
        }
        for i, a in enumerate(s["answers"])
        if a
    ]
    s["status"] = "waiting"
    _LATEST["id"] = sid  # type: ignore
    return public_session(s)


def patient_view(sid: str) -> dict:
    """Advice is only returned after the doctor has submitted it."""
    s = _get(sid)
    if s["status"] != "submitted":
        return {
            "id": sid,
            "status": s["status"],
            "step": s["step"],
            "language": s["language"],
        }
    return {
        "id": sid,
        "status": "submitted",
        "language": s["language"],
        "advice": s["submitted"],
        "demo": s["demo"],
    }


# ---------- doctor side ----------
def latest_session() -> dict | None:
    sid = _LATEST["id"]
    s = SESSIONS.get(sid) if sid else None
    if s and s["status"] in ("waiting", "drafted"):
        return public_session(s)
    return None


def queue() -> list:
    items = [s for s in SESSIONS.values() if s["status"] in ("waiting", "drafted")]
    items.sort(key=lambda x: x["created"], reverse=True)
    return [_summary(s) for s in items[:20]]


def _is_sample_consultation(text: str) -> bool:
    """True when the doctor used the built-in sample, so demo mode can show it well."""

    def flat(value: str) -> str:
        return " ".join(
            "".join(ch.lower() if ch.isalnum() else " " for ch in value or "").split()
        )

    sample = flat(demo_data.SAMPLE_DOCTOR_TRANSCRIPT)
    return bool(sample) and flat(text) == sample


async def _analyze(s: dict, transcript: str) -> tuple:
    """transcript -> (report, note). The model first, the careful parser second."""
    if config.llm_provider() == "offline":
        # The sample consultation has a hand-written report and translations, so
        # demo mode shows the whole flow instead of a half-translated one.
        if _is_sample_consultation(transcript):
            return _sample_report(), ""
        return llm.clean_report(intake.structure_offline(transcript)), ""
    try:
        return await asyncio.wait_for(
            llm.analyze_doctor(transcript, s.get("report") or s.get("profile")),
            timeout=30,
        )
    except Exception as exc:  # noqa: BLE001 - timeout or any model failure
        log.warning("Report analysis failed: %s", exc)
        return (
            llm.clean_report(intake.structure_offline(transcript)),
            "The model could not be reached, so the report was built with simple rules. "  # noqa: ISC004
            "Please check every line.",
        )


def _sample_report() -> dict:
    return llm.clean_report(demo_data.SAMPLE_DRAFT)


async def doctor_text(sid: str, text: str) -> dict:
    """Doctor speech already turned into text (typed, or dictated by the browser)."""
    s = _get(sid)
    if s["status"] not in ("waiting", "drafted"):
        raise ServiceError("No patient is waiting for advice", 409)
    text = _s(text)
    if not text:
        return {
            "ok": False,
            "retry": True,
            "error": "Nothing was written. Speak or type again.",
        }
    report, note = await _analyze(s, text)
    s["doctor_transcript"], s["draft"], s["status"] = text, report, "drafted"
    return {
        "ok": True,
        "transcript": text,
        "draft": report,
        "demo": s["demo"],
        "note": note,
        "brain": config.llm_provider(),
    }


async def doctor_audio(
    sid: str, audio: bytes | None, content_type: str = "audio/wav"
) -> dict:
    s = _get(sid)
    if s["status"] not in ("waiting", "drafted"):
        raise ServiceError("No patient is waiting for advice", 409)
    reason = "no audio was received" if not audio else "no Sarvam API key"
    if audio and config.has_sarvam():
        try:
            transcript = strip_control(
                await sarvam.speech_to_text(
                    audio, "en", content_type, mode="transcribe"
                )
            )
        except sarvam.SarvamError as exc:
            reason = str(exc)
        else:
            if not transcript:
                return {
                    "ok": False,
                    "retry": True,
                    "demo": s["demo"],
                    "reason": "empty",
                    "error": "No speech was heard. Tap the mic and speak again.",
                }
            report, note = await _analyze(s, transcript)
            s["doctor_transcript"], s["draft"], s["status"] = (
                transcript,
                report,
                "drafted",
            )
            return {
                "ok": True,
                "transcript": transcript,
                "draft": report,
                "demo": s["demo"],
                "note": note,
                "brain": config.llm_provider(),
            }
    if not config.demo_fallback_allowed():
        log.warning("Doctor speech failed: %s", reason)
        return {
            "ok": False,
            "error": f"Could not process the speech ({reason}). Please try again.",
        }
    report = _sample_report()
    s["doctor_transcript"] = demo_data.SAMPLE_DOCTOR_TRANSCRIPT
    s["draft"], s["status"] = report, "drafted"
    return {
        "ok": True,
        "transcript": s["doctor_transcript"],
        "draft": report,
        "demo": True,
        "note": "",
        "brain": "offline",
    }


# Drug names Sarvam often mishears. Only used on saaras:v4, which supports them.
DOCTOR_KEYTERMS = [
    "paracetamol",
    "dolo",
    "crocin",
    "ibuprofen",
    "amoxicillin",
    "augmentin",
    "azithromycin",
    "cetirizine",
    "omeprazole",
    "pantoprazole",
    "metformin",
    "amlodipine",
    "ors",
    "iron",
    "folic acid",
    "cough syrup",
]


async def doctor_transcribe(
    sid: str, audio: bytes | None, content_type: str = "audio/wav"
) -> dict:
    """Speech -> text for the doctor, one chunk at a time.

    The browser cuts a long consultation into <=25 s pieces and calls this for
    each, so a doctor is never rushed by a recording limit.
    """
    s = _get(sid)
    if s["status"] not in ("waiting", "drafted"):
        raise ServiceError("No patient is waiting for advice", 409)
    if not audio:
        return {"ok": False, "reason": "no audio was received"}
    if not config.has_sarvam():
        return {"ok": False, "reason": "no Sarvam API key", "demo": True}
    try:
        text = strip_control(
            await sarvam.speech_to_text(
                audio, "en", content_type, mode="transcribe", keyterms=DOCTOR_KEYTERMS
            )
        )
    except sarvam.SarvamError as exc:
        log.warning("Doctor transcription failed: %s", exc)
        return {"ok": False, "reason": str(exc)}
    return {"ok": bool(text), "transcript": text, "reason": "" if text else "empty"}


async def submit_advice(sid: str, payload: dict) -> dict:
    """Translate the doctor's reviewed report and hand it to the patient."""
    s = _get(sid)
    if s["status"] not in ("waiting", "drafted"):
        raise ServiceError("Nothing to submit", 409)
    report = llm.clean_report(payload)
    if not (report["advice"] or report["medicines"] or report["explain"]):
        raise ServiceError("Please add at least one line of advice")

    lang = s["language"]
    # Every piece is translated at the same time: one slow line does not hold up the rest.
    sem = asyncio.Semaphore(4)

    async def tr(text: str):
        async with sem:
            return await _translate_line(text, lang)

    whens = sorted({m["when"] for m in report["medicines"] if m["when"]})
    jobs = (
        ([report["explain"]] if report["explain"] else [])
        + report["advice"]
        + whens
        + ([report["follow_up"]] if report["follow_up"] else [])
    )
    results = await asyncio.gather(*(tr(j) for j in jobs)) if jobs else []
    by_text = {job: res for job, res in zip(jobs, results)}

    reasons = []
    explain, ok, why = (
        by_text.get(report["explain"], ("", True, ""))
        if report["explain"]
        else ("", True, "")
    )
    if not ok:
        reasons.append(why)
    advice = []
    for line in report["advice"]:
        t, ok, why = by_text.get(line, (line, False, "translation unavailable"))
        advice.append({"en": line, "text": t})
        if not ok:
            reasons.append(why)
    meds = []
    for m in report["medicines"]:
        t = m["when"]
        if m["when"]:
            t, ok, why = by_text.get(
                m["when"], (m["when"], False, "translation unavailable")
            )
            if not ok:
                reasons.append(why)
        meds.append({**m, "when_en": m["when"], "when": t})
    follow_en = report["follow_up"]
    follow, ok, why = (
        by_text.get(follow_en, ("", True, "")) if follow_en else ("", True, "")
    )
    if not ok:
        reasons.append(why)

    # A single listening script, in the patient's words, is what is spoken aloud.
    spoken = " ".join(
        x for x in [explain] + [a["text"] for a in advice] + [follow] if x
    )
    s["submitted"] = {
        "summary_en": report["summary"],
        "explanation": explain,
        "explanation_en": report["explain"],
        "advice": advice,
        "medicines": meds,
        "follow_up": follow,
        "follow_up_en": follow_en,
        "spoken": spoken,
        "fully_translated": not reasons,
    }
    s["status"] = "submitted"
    s["draft"] = report
    return {
        "ok": True,
        "fully_translated": not reasons,
        "reason": reasons[0] if reasons else "",
    }


# ---------- voice out ----------
async def tts(text: str, language: str) -> tuple:
    """(mp3 bytes or None, reason). None tells the browser to use its own voice."""
    if not (language == "en" or is_supported(language)) or not _s(text):
        return None, "Nothing to read out"
    if not config.has_sarvam():
        return None, "No Sarvam key, using the browser voice"
    try:
        return await sarvam.text_to_speech(text, language), ""
    except sarvam.SarvamError as exc:
        return None, str(exc)


def health() -> dict:
    return {
        "mode": config.mode(),
        "sarvam": config.has_sarvam(),
        "gemini": config.has_gemini(),
        "brain": config.llm_provider(),
        "languages": list(LANGUAGES),
        "questions": intake.QUESTION_KEYS,
        "total": intake.STEP_COUNT,
        "voices": {k: v[0][0] + "/" + v[0][1] for k, v in config.VOICES.items()},
    }


# Words that speech recognition often mangles for this clinic.
_KEYTERMS = {
    "te": ["జ్వరం", "నొప్పి", "తలనొప్పి", "దగ్గు", "పారాసిటమాల్", "కడుపు నొప్పి"],
    "ta": ["காய்ச்சல்", "வலி", "தலைவலி", "இருமல்", "பாராசிட்டமால்"],
    "or": ["ଜ୍ୱର", "ଯନ୍ତ୍ରଣା", "ମୁଣ୍ଡବିନ୍ଧା", "କାଶ", "ପାରାସିଟାମୋଲ"],
    "mr": ["ताप", "दुखी", "डोकेदुखी", "खोकला", "पॅरासिटामॉल"],
    "ml": ["പനി", "വേദന", "തലവേദന", "ചുമ", "പാരസെറ്റമോൾ"],
    "kn": ["ಜ್ವರ", "ನೋವು", "ತಲೆನೋವು", "ಕೆಮ್ಮು", "ಪ್ಯಾರಾಸಿಟಮಾಲ್"],
}


def _silent_wav(seconds: float = 1.0, rate: int = 16000) -> bytes:
    n = int(seconds * rate)
    hdr = (
        b"RIFF"
        + struct.pack("<I", 36 + n * 2)
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
    )
    return hdr + b"data" + struct.pack("<I", n * 2) + b"\x00\x00" * n


async def diagnose() -> dict:
    """Tiny real calls to each service so you can see EXACTLY what is wrong (/api/diagnose)."""
    out = {}

    async def check(name, enabled, coro_fn):
        if not enabled:
            out[name] = {"ok": False, "detail": "API key not set"}
            return
        started = time.time()
        try:
            detail = await coro_fn()
            out[name] = {
                "ok": True,
                "detail": str(detail)[:120],
                "ms": int((time.time() - started) * 1000),
            }
        except Exception as exc:  # noqa: BLE001 - report anything
            out[name] = {
                "ok": False,
                "detail": str(exc)[:240],
                "ms": int((time.time() - started) * 1000),
            }

    await check(
        "sarvam_speech_to_text",
        config.has_sarvam(),
        lambda: sarvam.speech_to_text(_silent_wav(), "te"),
    )
    await check(
        "sarvam_translate",
        config.has_sarvam(),
        lambda: sarvam.translate("Take rest and drink water.", "en", "te"),
    )
    await check("sarvam_text_to_speech", config.has_sarvam(), lambda: _tts_len())
    await check(
        "sarvam_chat_report",
        config.llm_provider() == "sarvam",
        lambda: sarvam.chat(
            llm.DOCTOR_SYSTEM,
            "The doctor said: Paracetamol 500 mg twice a day for three days. "
            "Drink water. Come back if fever persists.",
            max_tokens=400,
        ),
    )
    await check(
        "gemini_report",
        config.has_gemini() and config.llm_provider() == "gemini",
        lambda: llm._ask(
            llm.DOCTOR_SYSTEM, "The doctor said: take rest and drink water."
        ),
    )
    out["mode"] = config.mode()
    out["brain"] = config.llm_provider()
    out["gemini_needed"] = False
    out["demo_fallback_allowed"] = config.demo_fallback_allowed()
    out["voice"] = {
        "chain": {
            k: v
            for k, v in {
                k: [f"{m}/{s}" for m, s in v] for k, v in config.VOICES.items()
            }.items()
        },
        "pace": config.SARVAM_TTS_PACE,
        "pitch": config.SARVAM_TTS_PITCH,
        "temperature": config.SARVAM_TTS_TEMPERATURE,
    }
    return out


async def _tts_len():
    audio = await sarvam.text_to_speech("నమస్కారం, నేను మివాని.", "te")
    return f"{len(audio)} bytes of mp3"
