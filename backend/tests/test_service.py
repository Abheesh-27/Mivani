"""Runs with no API keys: everything falls back to the local rules.

python -m unittest discover -s backend/tests -t .
"""

import asyncio
import unittest

from backend import config, intake, llm, service


def run(coro):
    return asyncio.run(coro)


class TestParsers(unittest.TestCase):
    def test_explain_reads_like_sentences(self):
        text = intake.explain_offline(
            ["drink water", "take rest."], "come back in two days"
        )
        self.assertEqual(text, "Drink water. Take rest. come back in two days.")

    def test_age(self):
        self.assertEqual(intake.parse_age("thirty five years"), "35")
        self.assertEqual(intake.parse_age("I am 42"), "42")
        self.assertEqual(intake.parse_age("not sure"), "")

    def test_gender(self):
        self.assertEqual(intake.parse_gender("I am male"), "Male")
        self.assertEqual(intake.parse_gender("స్త్రీ"), "Female")

    def test_duration(self):
        self.assertIn("3", intake.parse_duration("three days"))

    def test_medicine_days_are_a_number(self):
        report = intake.structure_offline(
            "Paracetamol 500 mg twice a day for 3 days after food. Drink water."
        )
        med = report["medicines"][0]
        self.assertEqual(med["name"], "Paracetamol")
        self.assertEqual(med["dose"], "500 mg")
        self.assertEqual(med["days"], "3")

    def test_medicine_spoken_with_number_words(self):
        report = intake.structure_offline(
            "Paracetamol five hundred milligrams three times a day after food for three days."
        )
        med = report["medicines"][0]
        self.assertEqual(
            (med["name"], med["dose"], med["times_per_day"], med["days"]),
            ("Paracetamol", "500 mg", "3", "3"),
        )

    def test_parser_never_invents_a_medicine(self):
        report = intake.structure_offline("You should rest and drink plenty of water.")
        self.assertEqual(report["medicines"], [])


class TestFlow(unittest.TestCase):
    def _session(self):
        data = service.create_session("te")
        return data["id"]

    def test_bad_language_is_rejected(self):
        with self.assertRaises(service.ServiceError):
            service.create_session("xx")

    def test_full_flow_with_sample_data(self):
        sid = self._session()
        for i in range(5):
            res = run(service.record_answer(sid, i, None))
            self.assertTrue(res["ok"], res)

        done = run(service.finish_session(sid))
        self.assertEqual(done["status"], "waiting")
        self.assertTrue(done["report"]["problem"])
        self.assertEqual(len(done["originals"]), 5)
        self.assertIn(sid, [q["id"] for q in service.queue()])

        # Nothing is shown to the patient before the doctor signs.
        self.assertNotIn("advice", service.patient_view(sid))

        draft = run(
            service.doctor_text(
                sid,
                "Paracetamol 500 mg twice a day after food for "
                "three days. Drink plenty of water. "
                "Come back if fever persists.",
            )
        )
        self.assertTrue(draft["ok"])
        self.assertTrue(draft["draft"]["advice"])
        self.assertEqual(draft["draft"]["medicines"][0]["name"].lower(), "paracetamol")

        sent = run(
            service.submit_advice(
                sid, {**draft["draft"], "advice": draft["draft"]["advice"]}
            )
        )
        self.assertTrue(sent["ok"])

        view = service.patient_view(sid)
        self.assertEqual(view["status"], "submitted")
        self.assertTrue(view["advice"]["explanation"])
        self.assertTrue(view["advice"]["spoken"])
        self.assertEqual(view["advice"]["medicines"][0]["days"], "3")

    def test_typed_answer_skips_translation_for_name(self):
        sid = self._session()
        res = run(service.record_text(sid, 0, "Ravi"))
        self.assertTrue(res["ok"])
        self.assertEqual(res["value"], "Ravi")

    def test_skip_only_for_identity_questions(self):
        sid = self._session()
        self.assertTrue(service.skip_answer(sid, 1)["ok"])
        with self.assertRaises(service.ServiceError):
            service.skip_answer(sid, 3)

    def test_cannot_finish_without_problem(self):
        sid = self._session()
        run(service.record_text(sid, 0, "Ravi"))
        with self.assertRaises(service.ServiceError):
            run(service.finish_session(sid))

    def test_voice_and_brain_without_keys(self):
        self.assertEqual(config.llm_provider(), "offline")
        audio, reason = run(service.tts("నమస్కారం", "te"))
        self.assertIsNone(audio)
        self.assertIn("Sarvam", reason)

    def test_health_reports_all_languages(self):
        health = service.health()
        self.assertEqual(
            sorted(health["languages"]), ["kn", "ml", "mr", "or", "ta", "te"]
        )
        self.assertEqual(health["total"], 5)


class TestReportCleaning(unittest.TestCase):
    def test_bad_model_output_is_survivable(self):
        report = llm.clean_report(
            {
                "advice": "not a list",
                "medicines": [None, {"dose": "5"}],
                "summary": None,
            }
        )
        # A string where a list was expected becomes one line, not eight letters.
        self.assertEqual(report["advice"], ["not a list"])
        self.assertEqual(report["medicines"], [])
        self.assertEqual(report["summary"], "")

    def test_lists_are_capped(self):
        report = llm.clean_report({"advice": ["line %d" % i for i in range(40)]})
        self.assertEqual(len(report["advice"]), 12)


class TestPage(unittest.TestCase):
    """The page must load each script exactly once.

    A duplicated index.html loads app.js twice, so every tap is handled twice:
    the microphone starts and stops in the same tap, two sessions are created per
    language tap, and a typed answer skips the next question.
    """

    def setUp(self):
        self.html = (config.FRONTEND_DIR / "index.html").read_text(encoding="utf-8")

    def test_one_document(self):
        self.assertEqual(self.html.lower().count("<!doctype"), 1)
        self.assertEqual(self.html.lower().count("<html"), 1)
        self.assertEqual(self.html.lower().count("</html>"), 1)

    def test_each_script_once(self):
        for name in ("icons.js", "i18n.js", "voice.js", "app.js"):
            self.assertEqual(self.html.count(name), 1, name)
        self.assertEqual(self.html.count("styles.css"), 1)


class TestAnswers(unittest.TestCase):
    """A failed translation must not destroy an answer the app can read itself."""

    def test_age_survives_a_missing_translation(self):
        self.assertEqual(service._normalise("age", "34", "")["value"], "34")

    def test_gender_survives_a_missing_translation(self):
        self.assertEqual(service._normalise("gender", "male", "")["value"], "Male")

    def test_duration_survives_a_missing_translation(self):
        self.assertEqual(
            service._normalise("duration", "3 days", "")["value"], "For 3 days"
        )

    def test_digits_are_not_sent_for_translation(self):
        self.assertFalse(service._needs_translation("34", "te"))
        self.assertFalse(service._needs_translation("Abheesh", "te"))
        self.assertTrue(service._needs_translation("జ్వరం", "te"))


if __name__ == "__main__":
    unittest.main()
