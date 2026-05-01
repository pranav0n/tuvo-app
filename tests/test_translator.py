import unittest

from app.api.models import CalibrationAttempt, Feedback
from app.api.translator import (
    build_rules_from_calibration,
    build_rules_from_feedback,
    create_model_state,
    translate,
)


class TranslatorTests(unittest.TestCase):
    def test_onboarding_rules_correct_calibrated_phrase(self) -> None:
        attempts = [
            CalibrationAttempt(
                sentence_id="cal_01",
                spoken_text="please bwing tree fwesh spwing rolls to the twain station",
                corrected_text="please bring three fresh spring rolls to the train station",
            )
        ]
        rules = build_rules_from_calibration(attempts)
        state = create_model_state("test", "speaker-calibration", rules)

        result = translate("tree fwesh spwing rolls", state)

        self.assertEqual(result.corrected_text, "three fresh spring rolls")
        self.assertEqual(result.health.value, "needs_correction")
        self.assertTrue(result.applied_rules)

    def test_clear_speech_uses_default_interpretation(self) -> None:
        state = create_model_state("default", "gemma-base", [])

        result = translate("my voice is clear today", state)

        self.assertEqual(result.corrected_text, "my voice is clear today")
        self.assertEqual(result.health.value, "clear")
        self.assertEqual(result.applied_rules, [])

    def test_feedback_rules_are_learned_from_rejected_translation(self) -> None:
        state = create_model_state("default", "gemma-base", [])
        translation = translate("I need a wed folder", state)
        feedback = [
            Feedback(
                translation_id=translation.id,
                accepted=False,
                corrected_text="I need a red folder",
            )
        ]

        rules = build_rules_from_feedback(feedback, {translation.id: translation})

        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].phrase, "wed")
        self.assertEqual(rules[0].replacement, "red")


if __name__ == "__main__":
    unittest.main()
