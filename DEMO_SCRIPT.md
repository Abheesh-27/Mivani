# Demo script (3 minutes)

Open two windows, side by side:

- patient: `http://localhost:8000`
- doctor: `http://localhost:8000/#/doctor`

## 1. The patient arrives (45 s)

1. On the patient window, point at the six language cards. **"The patient chooses the
   language they think in, not the language the software was written in."**
2. Tap **తెలుగు**. Mivani greets the patient and asks the first question out loud.
3. Point at the question card: the question in Telugu, large; the English line above it is
   only for the receptionist standing next to them.
4. Tap the mic and answer: *"నా పేరు రవి"*. It stops by itself when you stop speaking.
   The next question is already speaking — no loading spinner between questions.
5. Answer age, gender, then the problem: *"మూడు రోజుల నుంచి జ్వరం మరియు ఒళ్ళు నొప్పి"*,
   then *"మూడు రోజులు"*.

**Line to say:** "Five questions, no forms, no keyboard. If the patient cannot speak they
can type or the receptionist can skip a question."

## 2. The doctor sees the patient (45 s)

6. Switch to the doctor window. The patient is already in the waiting room: name, age,
   gender, problem, duration, and the language they spoke.
7. Press **"Show the patient's own words"** — the Telugu original sits next to the English,
   so the doctor can check the machine did not invent anything.

## 3. The doctor speaks, the report appears (60 s)

8. Tap the mic **once**. It starts recording and keeps recording. Point out that there is
   **no timer and no limit** — talk for ten seconds or two minutes.
9. Say: *"Paracetamol 500 mg three times a day after food for three days. Drink plenty of
   fluids. Come back if the fever continues."*
10. Tap the mic **again** to stop. The screen shows, in order: *"Turning your words into
    text…"*, then *"Analysing what you said and writing the report…"*.
11. The report appears: summary for the file, advice lines, a medicine table with dose,
    times per day, when, and how many days, plus follow-up and the explanation the patient
    will hear. **"The doctor signs it, not the model."** Edit one line live to prove it.

## 4. The patient hears it in Telugu (30 s)

12. Press **Send to patient**. Switch to the patient window: the advice appears, translated,
    and is read out loud — explanation first, then each instruction, then the follow-up.
13. Press **Listen again** to replay it.

**Closing line:** "One Sarvam key does the hearing, the translating, the speaking and the
report. Gemini is optional."

---

## If there is no API key

The app still runs end to end with sample data, so the flow can be shown anywhere:

- the patient answers are sample answers for the chosen language;
- on the doctor screen press **"Use a sample consultation"** instead of talking;
- the report and the Telugu advice still appear.

Say clearly: *"This is sample data because there is no key on this machine. With the key it
is the same flow, live."*

## Questions to expect

**"Does this need Gemini?"** No. Sarvam covers speech in, translation, speech out and the
report. Gemini is a second choice only.

**"What if the recognition is wrong?"** The doctor sees both the English and the patient's
original words, and can edit every line of the report before the patient hears it.

**"What if the model hallucinates a medicine?"** It is told to use only what the doctor said
and to leave unknown fields empty; the doctor still signs the report. A rule-based fallback
is used if the model cannot be reached, and it also never invents a dose.

**"Is patient data stored?"** In memory only, cleared when the server restarts. A database
and login are the next step before a real clinic.

**"Why is it fast?"** Streaming voice, pre-fetched questions, no translation for name/age/
gender, and parallel translation of the report.
