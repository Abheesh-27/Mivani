# What changed in this build

## The app was not working: the page was loaded twice
- `frontend/index.html` contained the whole document twice (two `<!DOCTYPE html>` blocks,
  two sets of `<script>` tags). The browser therefore ran `app.js` and `voice.js` twice,
  so every tap was handled twice:
  - the patient's mic started and stopped in the same tap;
  - one language tap created two sessions and answers could land in the wrong one,
    so the doctor's waiting room stayed empty;
  - a typed answer advanced two questions, and `/finish` was never sent.
- The page is now a single document. One tap = one action, one session, one `/finish`,
  and the patient appears in the doctor's queue.
- `backend/tests/test_service.py` now fails if `index.html` ever contains a second
  document or loads any script twice.

## Answers that need no translation
- A number, a name or "3 days" is no longer sent for translation. It used to come back
  as the literal text "Translation unavailable" on the doctor's screen, because digits
  have no script to translate.
- Age, gender, duration and name are read from the patient's own words when the English
  translation is missing, so the doctor sees 34, not "Translation unavailable".

## Doctor's screen
- The patient card header shows the patient's name. It read "Unnamed patient" because the
  name lives under `profile`, not at the top level of the record.

## Demo mode shows the whole story
- "Use a sample consultation" with no API key now returns the hand-written sample report,
  which has the pre-reviewed Telugu/Tamil/Odia/Marathi/Malayalam/Kannada lines. Before,
  the rule parser re-split the sample sentence, so the patient screen showed English
  lines marked ENGLISH.


## Home screen
- Rebuilt from scratch (`frontend/app.js`, `frontend/styles.css`) — no leftover markup from the broken version.
- Six languages as large, tappable cards with the native name, English name and a spoken sample line.
- Greeting for the chosen language starts playing as soon as a language is picked, and the first question follows automatically, so the first screen is never silent or blank.

## First question renders clearly
- The question text is a single, centred, high-contrast line in the chosen language (e.g. Telugu "మీ పేరు ఏమిటి?"), with the English hint underneath in a smaller grey line.
- No mixed-script overflow, no clipped text: the card wraps at any width down to 320 px and was checked at 390 px and 1280 px.
- Question 1 is prefetched while the greeting is still speaking, so it appears instantly and without a flash of the previous question.

## Voice sounds warmer, less robotic
- Per-language voice chains in `backend/config.py`, chosen for a softer conversational tone:
  - Telugu `bulbul:v4-flash` / `kavitha_te_conversation`, falling back to `bulbul:v3` / `neha`
  - Tamil `ishita`, Kannada `neha`, Marathi `priya`, Malayalam `pooja`, Odia `ritu`
- Pace 0.95 (slightly slower, less clipped), pitch +0.03 (a touch brighter), temperature 0.55 (more natural prosody) at 22050 Hz.
- Sentence-level streaming: audio starts after the first sentence instead of waiting for the whole paragraph, which also removes the "dead air" that made it feel mechanical.

## Speech-to-text is clear and much faster
- Audio is converted to 16 kHz mono WAV in the browser, peak-normalised before upload, which is what the recogniser expects — this was the main cause of garbled patient answers.
- Name, age and gender skip translation entirely, so those answers come back immediately and accurately.
- Streaming playback plus prefetch of the greeting and all five questions at language selection.
- Report translation runs in parallel (`asyncio.gather`, concurrency 4) instead of one string at a time.

## Doctor microphone — tap to start, tap to stop, no limit
- The 30-second cap is gone. There is no `maxMs` on the doctor recorder at all; recording runs until the doctor taps stop. The UI says so: "No time limit. Speak as long as you need."
- Tap works now. The old mic button had an absolutely positioned glow ring on top of it that swallowed every pointer event, so taps did nothing or cancelled instantly. The ring is `pointer-events: none` and the button sits above it.
- A 500 ms guard prevents a double tap from starting and immediately stopping the recording.
- Long press is no longer needed for anything.

## Doctor's speech → report → explained to the patient
- Doctor audio is split into 24-second chunks, transcribed in parallel (3 workers) with a medical keyterm list (`paracetamol`, `dolo`, `crocin`, `amoxicillin`, `ORS`, `metformin`, …) so drug names survive transcription.
- The transcript is posted to `/doctor-text`, which asks the model to structure it: summary, advice lines, medicines (name, dose, times per day, when, days) and follow-up.
- The doctor edits that draft in the report panel, then submits. The backend translates every line and generates a plain-language explanation in the patient's language.
- The patient screen then reads the explanation aloud in their language, followed by the medicines and the follow-up.
- Spoken numbers are parsed ("five hundred milligrams" → 500 mg), and "for three days" → "For 3 days".

## Gemini API key
Not needed. Sarvam alone covers speech-to-text (`saaras:v4`), translation (`mayura:v1`), text-to-speech (`bulbul`) and the report analysis (`sarvam-105b-conversations`). `GEMINI_API_KEY` is optional and only used as a second-choice brain if you set it. Without any key the app still runs end to end in demo mode so the flow can be shown.

## Run it
```
docker compose up --build
```
Patient screen: `/` · Doctor screen: `/#/doctor`
