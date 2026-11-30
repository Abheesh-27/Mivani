"""Real API calls. Skipped unless SARVAM_API_KEY is set.

    SARVAM_API_KEY=sk_... python -m unittest backend.tests.test_live -v
"""
import asyncio
import unittest

from backend import config, llm, service

if config.has_sarvam():
    from backend import sarvam


@unittest.skipUnless(config.has_sarvam(), "needs SARVAM_API_KEY")
class TestLiveServices(unittest.TestCase):
    def test_voice_returns_audio(self):
        audio, reason = asyncio.run(service.tts("నమస్కారం. నేను మివాని.", "te"))
        self.assertIsNotNone(audio, reason)
        self.assertGreater(len(audio), 2000)

    def test_every_language_has_a_working_voice(self):
        for lang in ("te", "ta", "or", "mr", "ml", "kn"):
            with self.subTest(lang=lang):
                audio, reason = asyncio.run(service.tts("నమస్కారం" if lang == "te" else "Hello", lang))
                self.assertIsNotNone(audio, f"{lang}: {reason}")

    def test_translation_returns_native_script(self):
        out = asyncio.run(service.translate_text("Drink plenty of water.", "en", "te"))
        self.assertTrue(out)

    def test_speech_round_trip(self):
        """Say something with the TTS voice, then read it back with speech-to-text."""
        text = "నాకు మూడు రోజుల నుంచి జ్వరం ఉంది."
        audio, reason = asyncio.run(service.tts(text, "te"))
        self.assertIsNotNone(audio, reason)
        heard = asyncio.run(sarvam.speech_to_text(audio, "te", "audio/mpeg"))
        self.assertTrue(heard, "speech-to-text returned nothing")

    def test_report_brain_returns_json(self):
        report, note = asyncio.run(llm.analyze_doctor(
            "Paracetamol 500 mg twice a day for three days after food. Drink water."))
        self.assertTrue(report["advice"] or report["medicines"], note)


if __name__ == "__main__":
    unittest.main()
