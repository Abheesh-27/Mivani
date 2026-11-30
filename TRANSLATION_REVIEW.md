# Translation review — required before a real clinic uses this

**Status: only the Telugu strings come from a reviewed source (the original design
screenshots). Every Tamil, Odia, Marathi, Malayalam and Kannada string below was written
for this build and has NOT been checked by a native speaker.** Treat them as drafts.

A wrong medical instruction in the wrong language is worse than an English one. Before this
goes in front of patients, one speaker of each language must read the strings in
`frontend/i18n.js` and sign this file off.

## What to check, in order of risk

1. **Questions** (`q.name`, `q.age`, `q.gender`, `q.problem`, `q.duration`) — spoken to the
   patient, so they must sound like a person, not a form.
2. **Wait and advice labels** (`waitTitle`, `waitSub`, `adviceTitle`, `explainTitle`,
   `medicineTitle`, `followUpTitle`) — shown while the patient is anxious.
3. **Mic states** (`listening`, `processing`, `tapToSpeak`, `stopHint`, `retry`) — these are
   the words a patient hears when something goes wrong.
4. **Medicine table headers** (`th[0..3]`) — dose, times per day, when, how many days.
5. **Buttons** (`hearAgain`, `skip`, `typeInstead`, `newPatient`, `listenAgain`, `next`).

## Strings

| Key | English meaning | Telugu (reviewed) | Other five |
| --- | --- | --- | --- |
| `greeting` | Hello. I am Mivani, the clinic receptionist. | నమస్కారం. నేను మివాని, ఈ క్లినిక్ రిసెప్షనిస్ట్. | draft |
| `q.name` | What is your name? | మీ పేరు ఏమిటి? | draft |
| `q.age` | How old are you? | మీ వయస్సు ఎంత? | draft |
| `q.gender` | Are you male or female? | మీరు పురుషుడా, స్త్రీయా? | draft |
| `q.problem` | Please tell me what your problem is. | మీకు ఏ సమస్య ఉంది? దయచేసి చెప్పండి. | draft |
| `q.duration` | For how many days have you had this? | ఈ సమస్య ఎన్ని రోజుల నుంచి ఉంది? | draft |
| `listening` | Listening… speak | వింటున్నాను… మాట్లాడండి | draft |
| `processing` | Understanding… | అర్థం చేసుకుంటున్నాను… | draft |
| `tapToSpeak` | Tap the mic to speak | మాట్లాడటానికి మైక్ నొక్కండి | draft |
| `stopHint` | Tap again to stop | ఆపడానికి మళ్ళీ నొక్కండి | draft |
| `retry` | Sorry, I did not hear that. Please say it again. | క్షమించండి, వినిపించలేదు. మళ్ళీ చెప్పండి. | draft |
| `waitTitle` | Thank you. Please wait. | ధన్యవాదాలు. దయచేసి వేచి ఉండండి. | draft |
| `adviceTitle` | Doctor's advice | డాక్టర్ గారి సలహా | draft |
| `explainTitle` | What the doctor said | డాక్టర్ గారు చెప్పినది | draft |
| `medicineTitle` | Medicines | మందులు | draft |
| `followUpTitle` | What to do next | తరువాత ఏమి చేయాలి | draft |
| `th[0..3]` | Medicine/dose · times a day · when · days | మందు, మోతాదు · రోజుకు ఎన్ని సార్లు · ఎప్పుడు తీసుకోవాలి · ఎన్ని రోజులు | draft |
| `hearAgain` | Hear it again | మళ్ళీ వినండి | draft |
| `skip` | Skip | దాటవేయి | draft |
| `typeInstead` | Type instead | టైప్ చేయండి | draft |
| `newPatient` | New patient | కొత్త రోగి | draft |

## Machine translation of the doctor's advice

The advice shown to the patient is translated at runtime by Sarvam (`mayura:v1`,
`modern-colloquial`). Two safeguards are in the code and should stay:

- a translation that comes back in Latin script is treated as a failure, and the other
  provider is tried instead;
- anything that still cannot be translated is shown in English, marked as English, and the
  patient screen says so.

Before a real clinic, collect 30 real doctor sentences per language, run them through
`POST /api/session/{id}/submit`, and have a clinician read the output. Medical phrasing
("after food", "thrice daily", "come back if fever persists") is where machine translation
is weakest.

## Sign-off

| Language | Reviewer | Date | Notes |
| --- | --- | --- | --- |
| Telugu | original design screenshots | — | lines from the first build |
| Tamil | | | |
| Odia | | | |
| Marathi | | | |
| Malayalam | | | |
| Kannada | | | |
