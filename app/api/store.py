from __future__ import annotations

from dataclasses import dataclass, field

from app.api.models import (
    CalibrationAttempt,
    CalibrationSentence,
    Feedback,
    ModelState,
    new_id,
    utc_now,
)
from app.api.translator import (
    build_rules_from_calibration,
    build_rules_from_feedback,
    create_model_state,
    model_label_for_today,
    summarize_patterns,
    translate as run_translation,
)


CALIBRATION_SENTENCES = [
    CalibrationSentence(
        id="cal_01",
        text="Please bring three fresh spring rolls to the train station.",
        target_patterns=["r/l blend", "fricative clarity", "consonant clusters"],
    ),
    CalibrationSentence(
        id="cal_02",
        text="The quick brown fox jumps over the lazy dog.",
        target_patterns=["full phoneme coverage", "pace", "vowel placement"],
    ),
    CalibrationSentence(
        id="cal_03",
        text="My thoughts are clear even when my voice needs a second voice.",
        target_patterns=["th sounds", "sibilants", "phrase rhythm"],
    ),
]


@dataclass(slots=True)
class TuvoStore:
    calibration_attempts: list[CalibrationAttempt] = field(default_factory=list)
    feedback_items: list[Feedback] = field(default_factory=list)
    translations: dict[str, object] = field(default_factory=dict)
    translation_order: list[str] = field(default_factory=list)
    model_states: list[ModelState] = field(default_factory=list)
    speaker_id: str = field(default_factory=lambda: new_id("speaker"))

    def __post_init__(self) -> None:
        if not self.model_states:
            self.model_states.append(
                ModelState(
                    id="gemma_default",
                    label="Gemma default",
                    created_at=utc_now(),
                    rules=[],
                    source="Base state used for clear speech and fallback restoration.",
                )
            )

    @property
    def active_model_state(self) -> ModelState:
        return self.model_states[-1]

    def prompts(self) -> list[dict[str, object]]:
        return [item.to_dict() for item in CALIBRATION_SENTENCES]

    def status(self) -> dict[str, object]:
        recent_states = self.model_states[-8:]
        return {
            "device": {
                "id": "tuvo-wearable-devkit",
                "connection": "Bluetooth 5.1 simulated",
                "battery": 86,
                "recordButton": "ready",
                "playButton": "ready",
            },
            "calibrationSentences": self.prompts(),
            "activeModelState": self.active_model_state.to_dict(),
            "modelStates": [state.to_dict() for state in recent_states],
            "translations": [
                self.translations[item_id].to_dict()
                for item_id in self.translation_order[:8]
            ],
            "feedbackCount": len(self.feedback_items),
            "patternSummary": summarize_patterns(
                rule for state in self.model_states for rule in state.rules
            ),
            "speakerProfile": {
                "id": self.speaker_id,
                "calibrationSamples": len(self.calibration_attempts),
                "learnedRules": sum(len(state.rules) for state in self.model_states),
            },
        }

    def history(self) -> dict[str, object]:
        return {
            "modelStates": [state.to_dict() for state in self.model_states[-8:]],
            "translations": [
                self.translations[item_id].to_dict()
                for item_id in self.translation_order
            ],
            "feedback": [item.to_dict() for item in self.feedback_items],
            "restorePolicy": "Gemma default, seven recent states, and all historical corrections are retained in the local prototype store.",
        }

    def submit_onboarding(self, payload: dict[str, object]) -> dict[str, object]:
        raw_attempts = payload.get("attempts")
        if not isinstance(raw_attempts, list) or len(raw_attempts) < len(CALIBRATION_SENTENCES):
            raise ValueError("Submit one spoken and corrected attempt for each onboarding sentence")

        known_ids = {sentence.id for sentence in CALIBRATION_SENTENCES}
        attempts: list[CalibrationAttempt] = []
        for raw in raw_attempts:
            if not isinstance(raw, dict):
                raise ValueError("Each onboarding attempt must be an object")
            sentence_id = str(raw.get("sentenceId", "")).strip()
            spoken_text = str(raw.get("spokenText", "")).strip()
            corrected_text = str(raw.get("correctedText", "")).strip()
            if sentence_id not in known_ids:
                raise ValueError(f"Unknown calibration sentence: {sentence_id}")
            if not spoken_text or not corrected_text:
                raise ValueError("Onboarding attempts require spokenText and correctedText")
            attempts.append(
                CalibrationAttempt(
                    sentence_id=sentence_id,
                    spoken_text=spoken_text,
                    corrected_text=corrected_text,
                )
            )

        self.calibration_attempts.extend(attempts)
        rules = build_rules_from_calibration(attempts)
        if rules:
            self.model_states.append(
                create_model_state(
                    label="Personalized Gemma state from onboarding",
                    source="speaker-calibration",
                    rules=rules,
                )
            )
        return self.status()

    def translate(self, payload: dict[str, object]) -> dict[str, object]:
        text = str(payload.get("text", "")).strip()
        if not text:
            raise ValueError("Translation requires text")

        result = run_translation(text, self.active_model_state)
        self.translations[result.id] = result
        self.translation_order.insert(0, result.id)
        self.translation_order = self.translation_order[:25]
        return {"translation": result.to_dict(), "status": self.status()}

    def submit_feedback(self, payload: dict[str, object]) -> dict[str, object]:
        translation_id = str(payload.get("translationId", "")).strip()
        if translation_id not in self.translations:
            raise ValueError("Feedback references an unknown translation")

        accepted = bool(payload.get("accepted", False))
        corrected_text = str(payload.get("correctedText", "")).strip()
        note = str(payload.get("note", "")).strip()
        source_translation = self.translations[translation_id]
        if not corrected_text:
            corrected_text = source_translation.corrected_text

        feedback = Feedback(
            translation_id=translation_id,
            accepted=accepted,
            corrected_text=corrected_text,
            note=note,
        )
        self.feedback_items.insert(0, feedback)

        feedback_rules = build_rules_from_feedback(self.feedback_items, self.translations)
        calibration_rules = build_rules_from_calibration(self.calibration_attempts)
        all_rules = [*calibration_rules, *feedback_rules]
        if feedback_rules:
            self.model_states.append(
                create_model_state(
                    label=model_label_for_today(),
                    source="daily-feedback",
                    rules=all_rules,
                )
            )

        return {
            "feedback": feedback.to_dict(),
            "status": self.status(),
        }


STORE = TuvoStore()
