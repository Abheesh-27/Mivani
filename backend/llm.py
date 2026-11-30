"""The 'brain' that turns the doctor's speech into a report.

Order of preference (config.llm_provider):
  sarvam  -> sarvam-105b-conversations  (works with the one Sarvam key)
  gemini  -> Gemini flash               (only if GEMINI_API_KEY is set)
  offline -> plain rules in intake.py   (no key at all)

Whatever is chosen, the model only reorganises what the doctor said. It never
adds a medicine, a dose, a number of days or an instruction of its own.
"""
import json
import logging
import re

from . import config, gemini, intake, sarvam

log = logging.getLogger("mivani.llm")

DOCTOR_SYSTEM = (
    "You are the scribe for a rural clinic receptionist. The doctor has just spoken about one patient. "
    "Turn those words into a short structured report for the patient file, and into words the patient can "
    "understand.\n"
    "Reply with JSON only, exactly these keys:\n"
    '{"summary": string, "advice": [string], "medicines": [{"name": string, "dose": string, '
    '"times_per_day": string, "when": string, "days": string}], "follow_up": string, "explain": string}\n'
    "Rules:\n"
    "- Use ONLY what the doctor said. Never diagnose, never add a medicine, dose, duration or instruction "
    "the doctor did not say. If something was not said, use an empty string.\n"
    "- summary: one clinical line for the doctor's file, max 25 words, e.g. 'Fever with body pain for 3 "
    "days; advised paracetamol, fluids and review if fever persists.'\n"
    "- advice: short, plain patient instructions, one per line, no numbering.\n"
    "- medicines: only medicines the doctor actually named. Numbers as digits.\n"
    "- follow_up: when to come back, or an empty string.\n"
    "- explain: 2 to 4 short second-person sentences that a kind receptionist would say to the patient, "
    "in simple English, no medical jargon, ending with the follow-up if there is one.\n"
    "Output JSON only, no code fence, no commentary."
)

REPORT_SYSTEM = (
    "You tidy a clinic intake note. The patient answered by voice in an Indian language; you get their "
    "original words (speech recognition, small errors possible) plus a machine English translation. "
    'Trust the original; the translation is only a hint. Reply with JSON only: {"problem": string, '
    '"duration": string}. "problem" is a short noun phrase such as "Fever and body pain"; "duration" '
    'looks like "For 3 days". If unclear, copy the patient\'s words. Never diagnose.'
)


class LlmError(Exception):
    pass


def _json_from(text: str) -> dict:
    """Pull the first JSON object out of a model reply (fences, chatter, ...)."""
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    try:
        return json.loads(raw)
    except ValueError:
        pass
    start, depth = None, 0
    for i, ch in enumerate(raw):
        if ch == "{":
            if start is None:
                start = i
            depth += 1
        elif ch == "}" and start is not None:
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(raw[start:i + 1])
                except ValueError:
                    start, depth = None, 0
    raise LlmError("the model did not return JSON")


async def _ask(system: str, user: str, max_tokens: int = 900) -> dict:
    """Ask whichever model is configured, then fall back down the chain."""
    provider = config.llm_provider()
    order = [provider]
    if provider == "sarvam":
        order.append("gemini")
    elif provider == "gemini":
        order.append("sarvam")
    errors = []
    for name in order:
        try:
            if name == "sarvam" and config.has_sarvam():
                reply = await sarvam.chat(system, user, max_tokens=max_tokens)
                return _json_from(reply)
            if name == "gemini" and config.has_gemini():
                return await gemini.generate_json(system, user)
        except (sarvam.SarvamError, gemini.GeminiError, LlmError) as exc:
            errors.append(f"{name}: {exc}")
            log.info("%s could not write the report: %s", name, exc)
    raise LlmError("; ".join(errors) or "no model is configured")


# ---------------- the doctor's report ----------------
def clean_report(raw: dict) -> dict:
    """Right types, trimmed, capped. Never raises."""
    raw = raw if isinstance(raw, dict) else {}

    def s(value) -> str:
        return str(value or "").strip()

    advice_raw = raw.get("advice") or []
    if isinstance(advice_raw, str):        # a model that ignored the schema
        advice_raw = [advice_raw]
    if not isinstance(advice_raw, (list, tuple)):
        advice_raw = []
    advice = [s(a) for a in advice_raw if isinstance(a, (str, int, float)) and s(a)][:12]

    meds_raw = raw.get("medicines") or []
    if not isinstance(meds_raw, (list, tuple)):
        meds_raw = []
    meds = []
    for m in list(meds_raw)[:10]:
        if not isinstance(m, dict) or not s(m.get("name")):
            continue
        meds.append({k: s(m.get(k)) for k in ("name", "dose", "times_per_day", "when", "days")})
    follow = s(raw.get("follow_up"))
    explain = s(raw.get("explain"))
    if not explain:
        explain = intake.explain_offline(advice, follow)
    return {
        "summary": s(raw.get("summary")),
        "advice": advice,
        "medicines": meds,
        "follow_up": follow,
        "explain": explain,
    }


def _patient_context(patient: dict) -> str:
    if not patient:
        return "No intake details are available."
    bits = [f"name={patient.get('name') or patient.get('name_native') or 'unknown'}",
            f"age={patient.get('age') or 'unknown'}",
            f"gender={patient.get('gender') or 'unknown'}",
            f"problem={patient.get('problem') or 'unknown'}",
            f"duration={patient.get('duration') or 'unknown'}"]
    return "Patient: " + ", ".join(bits) + "."


async def analyze_doctor(transcript: str, patient: dict | None = None) -> tuple:
    """Return (report, note). Falls back to the rule parser, which never fails."""
    transcript = (transcript or "").strip()
    if not transcript:
        return clean_report({}), ""
    user = _patient_context(patient or {}) + "\n\nThe doctor said:\n" + transcript
    try:
        return clean_report(await _ask(DOCTOR_SYSTEM, user, max_tokens=900)), ""
    except LlmError as exc:
        note = ("The report was built with simple rules because the model could not be reached "
                f"({exc}). Please check every line.")
        log.warning("Falling back to the rule parser: %s", exc)
        return clean_report(intake.structure_offline(transcript)), note


async def polish_intake(answers: list, language_name: str = "") -> dict:
    """Tidy the five answers into problem + duration for the doctor."""
    lines = [f"Patient language: {language_name}"]
    for a in answers:
        if not isinstance(a, dict):
            continue
        lines.append(f"{a.get('key')}: original={a.get('native', '')!r} | machine English={a.get('english', '')!r}")
    return await _ask(REPORT_SYSTEM, "\n".join(lines), max_tokens=300)
