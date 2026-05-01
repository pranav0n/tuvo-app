from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SpeakerHealth(str, Enum):
    CLEAR = "clear"
    NEEDS_CORRECTION = "needs_correction"


@dataclass(slots=True)
class CalibrationSentence:
    id: str
    text: str
    target_patterns: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "targetPatterns": self.target_patterns,
        }


@dataclass(slots=True)
class CalibrationAttempt:
    sentence_id: str
    spoken_text: str
    corrected_text: str
    created_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sentenceId": self.sentence_id,
            "spokenText": self.spoken_text,
            "correctedText": self.corrected_text,
            "createdAt": self.created_at,
        }


@dataclass(slots=True)
class CorrectionRule:
    phrase: str
    replacement: str
    confidence: float
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "phrase": self.phrase,
            "replacement": self.replacement,
            "confidence": round(self.confidence, 3),
            "source": self.source,
        }


@dataclass(slots=True)
class ModelState:
    id: str
    label: str
    created_at: str
    rules: list[CorrectionRule]
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "createdAt": self.created_at,
            "rules": [rule.to_dict() for rule in self.rules],
            "source": self.source,
        }


@dataclass(slots=True)
class TranslationResult:
    id: str
    received_text: str
    corrected_text: str
    health: SpeakerHealth
    health_score: float
    model_state_id: str
    explanation: str
    applied_rules: list[CorrectionRule]
    created_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "receivedText": self.received_text,
            "correctedText": self.corrected_text,
            "health": self.health.value,
            "healthScore": round(self.health_score, 3),
            "modelStateId": self.model_state_id,
            "explanation": self.explanation,
            "appliedRules": [rule.to_dict() for rule in self.applied_rules],
            "createdAt": self.created_at,
        }


@dataclass(slots=True)
class Feedback:
    translation_id: str
    accepted: bool
    corrected_text: str
    note: str = ""
    created_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "translationId": self.translation_id,
            "accepted": self.accepted,
            "correctedText": self.corrected_text,
            "note": self.note,
            "createdAt": self.created_at,
        }


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}"
