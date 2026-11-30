# Mivani

A clinic receptionist that speaks the patient's language, writes down what the doctor
says, and then explains the doctor's advice back to the patient in that same language.

Six languages: **Telugu, Tamil, Odia, Marathi, Malayalam, Kannada.**

```
patient picks a language
  -> Mivani speaks: name, age, gender, problem, how many days
  -> the answers appear on the doctor's screen, in English, with the patient's own words kept
  -> the doctor taps the mic, talks for as long as they like, taps again
  -> the model turns that speech into a report (summary, advice, medicines, follow-up, plain explanation)
  -> the doctor checks and edits every line, presses "Send to patient"
  -> the patient's screen shows the advice and reads it aloud, translated
```

---

## Does this need a Gemini API key?

**No.** `SARVAM_API_KEY` alone runs the entire app:

| Job | Sarvam endpoint |
| --- | --- |
| Patient's and doctor's speech -> text | `/speech-to-text` (`saaras:v4`) |
| Patient speech -> English for the doctor | `/translate` (`mayura:v1`) |
| Mivani's voice + the patient's advice read aloud | `/text-to-speech` (`bulbul`) |
| Turning the doctor's words into the report | `/v1/chat/completions` (`sarvam-105b-conversations`) |

`GEMINI_API_KEY` is optional and is only ever a *second* choice if the Sarvam chat call
fails. With no Gemini key, nothing is lost. With neither key, the app runs in demo mode
with sample data so the flow can still be shown.

---

## Run it

### Docker (recommended)

```bash
cp .env.example .env      # then put your SARVAM_API_KEY in .env
docker compose up --build
# open http://localhost:8000        patient screen
# open http://localhost:8000/#/doctor  doctor screen
```

Without a key it still starts, in demo mode.

### Without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export SARVAM_API_KEY=sk_...        # optional; omit for demo mode
uvicorn backend.app:app --reload --port 8000
```

Microphones need **HTTPS or localhost**. On a phone, put the app behind HTTPS (a tunnel
is fine) or the browser will silently refuse `getUserMedia`.

### Health and self-test

- `GET /api/health` – which mode, which brain, which voice per language.
- `GET /api/diagnose` – makes one tiny real call to each Sarvam service (speech, translate,
  voice, chat) and tells you exactly which one is failing and why. Open it in the browser
  after adding a key.

---

## What was fixed in this build

**The home screen.** The old home was dominated by a long greeting that re-rotated every
2.6 seconds, so the page looked broken and the language buttons moved. It is now a static
screen: title, one line, six language cards, nothing that animates.

**The first question.** It is now a real card: the question in the patient's own script at
38–40 px, the English line above it in small type for staff, plus a "hear it again" button.
The greeting is one short sentence, not a paragraph.

**The voice sounds robotic.** Every language now has an explicit voice, and the delivery is
tuned for warmth rather than speed: `pace 0.95`, `pitch +0.03`, `temperature 0.55`, 22 kHz.
Telugu uses `bulbul:v4-flash` with the `kavitha_te_conversation` persona (a conversational
voice, not a newsreader). The other five use the calm female `bulbul:v3` voices. Any voice
Sarvam rejects is skipped and the next one in the chain is tried automatically, so a wrong
voice name can never leave the app silent.

**The doctor's mic turned off by itself.** Two causes, both removed:
1. the recorder was created with a 30-second cap that stopped it automatically;
2. a 320 ms "last tap" guard plus a per-render event listener meant the same tap could be
   seen twice — start, then an immediate stop.
Now there is no time limit at all, the handlers are delegated at document level (re-painting
the screen cannot kill them), and a 500 ms guard only ignores a *duplicate* of the same tap.
The microphone stream is opened once and kept open for the whole visit; it is never
re-requested per tap, which was the real cause of the flicker.

**Speech was slow.** Four changes:
- voice is streamed from `/api/tts` (`/text-to-speech/stream`, mp3) so audio starts before
  the sentence is finished;
- all five questions and the greeting are pre-fetched as soon as the language is picked, so
  each question is instant;
- name, age and gender are no longer sent for translation — they are parsed from the
  patient's own words;
- the doctor's report and advice translations run in parallel (`asyncio.gather`).
Speech-to-text is one request per answer, WAV 16 kHz mono, noise-suppressed and normalised,
with a single retry and no double upload.

**The doctor's speech did not render properly.** The doctor's audio is now transcribed in
24-second chunks (so a long consultation is never rejected by the REST limit), with common
drug names passed as `keyterms` so "paracetamol" stops arriving as "para cetamol". The
transcript is shown on screen under "What I heard", and the doctor can edit every field of
the report before sending.

**There was no report.** Now the doctor's speech goes through the model and comes back as
a structured report — summary, advice lines, a medicine table, follow-up, and a plain-language
explanation — which the doctor reviews, edits and sends. Only then does the patient see it,
and the advice is spoken in their language.

---

## How the speed is kept

| Step | What happens |
| --- | --- |
| Language tap | session created, greeting + 5 questions pre-fetched as audio |
| Answer | one `speech-to-text` call, one `translate` call (only for problem and duration) |
| Next question | audio already cached, starts immediately |
| Doctor stops talking | chunks transcribed in parallel (3 at a time), then one chat call |
| Send | every line translated in parallel, 4 at a time |
| Patient screen | each piece pre-fetched, then played in order |

The TTS cache is in memory on the server (`Cache-Control: private, max-age=86400` on the
response), and the browser keeps the blobs, so repeated lines are free.

---

## Project layout

```
backend/
  app.py        FastAPI routes + static frontend
  service.py    the whole flow: intake, doctor, report, submit, patient view
  llm.py        doctor speech -> structured report (Sarvam chat, Gemini, rule parser)
  sarvam.py     speech-to-text, translate, text-to-speech (streaming), chat
  gemini.py     optional second brain
  intake.py     answer parsers and the no-key fallbacks
  languages.py  the six languages, script checks, control-character stripping
  config.py     every setting, every voice, read from the environment
  demo_data.py  sample patient and sample report (demo mode only)
  tests/        unittest suite, runs with no keys
frontend/
  index.html    one page
  app.js        screens, mic state machine, doctor report editor
  voice.js      recording (no limits), WAV conversion, streaming playback
  i18n.js       every patient-facing string, six languages
  icons.js      inline SVG
  styles.css    one stylesheet
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/session` | `{language}` -> session id |
| POST | `/api/session/{id}/answer` | multipart `index` + `audio` -> transcript, English value |
| POST | `/api/session/{id}/answer-text` | typed answer |
| POST | `/api/session/{id}/skip` | skip name/age/gender |
| POST | `/api/session/{id}/finish` | build the intake report, put the patient in the queue |
| GET | `/api/session/{id}` | patient view; advice only after the doctor submits |
| GET | `/api/doctor/queue` | waiting room |
| GET | `/api/doctor/session/{id}` | full patient record for the doctor |
| POST | `/api/session/{id}/doctor-transcribe` | one audio chunk -> English text |
| POST | `/api/session/{id}/doctor-text` | text -> draft report |
| POST | `/api/session/{id}/submit` | reviewed report -> translated advice for the patient |
| GET | `/api/tts?text=&lang=` | streaming mp3, or 204 so the browser uses its own voice |

Sessions live in memory. Restarting the server clears them; that is deliberate for a demo,
and the one place to add a database before real clinic use.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| No sound at all | No `SARVAM_API_KEY`: `/api/tts` returns 204 and the browser's own voice takes over. A toast tells you. |
| "Microphone access is blocked" | The page is not on HTTPS/localhost, or the permission was denied. Both the patient and doctor screens say so instead of failing silently. |
| "No speech was recognised" | Too quiet or too far away. Speak again, or use "Type instead". |
| Report has a warning banner | The model was unreachable, so the rule parser built the report. Check every line before sending. |
| A line still in English | Translation for that line failed; the patient screen marks it and shows a note. `/api/diagnose` will tell you why. |

## Limits worth knowing

- Advice is only ever what the doctor said. The model is instructed not to diagnose or invent
  a medicine, dose or duration; an empty field stays empty.
- All non-Telugu strings need a native speaker's review before a real clinic uses them. See
  `TRANSLATION_REVIEW.md`.
- The doctor screen is not authenticated. Put it behind your clinic's login before deploying.
