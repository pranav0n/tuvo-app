from __future__ import annotations

import difflib
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Iterable

from app.api.models import (
    CalibrationAttempt,
    CalibrationSentence,
    CorrectionRule,
    Feedback,
    ModelState,
    SpeakerHealth,
    TranslationResult,
    new_id,
    utc_now,
)


CALIBRATION_SENTENCES: list[CalibrationSentence] = [
    CalibrationSentence(
        id="sibilance-rhythm",
        text="Please bring three fresh spring rolls to the train station.",
        target_patterns=["sibilance", "r/th articulation", "consonant clusters"],
    ),
    CalibrationSentence(
        id="plosive-clarity",
        text="The quick brown fox jumps over the lazy dog by breakfast.",
        target_patterns=["plosives", "vowel shifts", "word boundary clarity"],
    ),
    CalibrationSentence(
        id="intent-preservation",
        text="My thoughts are clear even when my voice needs a second voice.",
        target_patterns=["semantic intent", "pacing", "terminal consonants"],
    ),
]


DEFAULT_RULES: list[CorrectionRule] = [
    CorrectionRule("tree", "three", 0.72, "gemma-base"),
    CorrectionRule("fwee", "three", 0.69, "gemma-base"),
    CorrectionRule("sink", "think", 0.7, "gemma-base"),
    CorrectionRule("dis", "this", 0.71, "gemma-base"),
    CorrectionRule("dat", "that", 0.71, "gemma-base"),
    CorrectionRule("wight", "right", 0.68, "gemma-base"),
    CorrectionRule("wain", "rain", 0.68, "gemma-base"),
    CorrectionRule("twain", "train", 0.74, "gemma-base"),
    CorrectionRule("spwing", "spring", 0.73, "gemma-base"),
    CorrectionRule("bwown", "brown", 0.73, "gemma-base"),
    CorrectionRule("vot", "what", 0.65, "gemma-base"),
    CorrectionRule("ze", "the", 0.65, "gemma-base"),
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z']+", text.lower())


def _compile_rules(source: str, target: str, source_label: str) -> list[CorrectionRule]:
    source = _normalize(source).lower()
    target = _normalize(target).lower()
    if not source or not target or source == target:
        return []

    source_words = _tokenize(source)
    target_words = _tokenize(target)
    if not source_words or not target_words:
        return []

    matcher = difflib.SequenceMatcher(a=source_words, b=target_words)
    replacements: list[tuple[str, str]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in {"replace", "delete"} and i2 > i1 and j2 > j1:
            source_chunk = source_words[i1:i2]
            target_chunk = target_words[j1:j2]
            replacements.append((" ".join(source_chunk), " ".join(target_chunk)))
            if len(source_chunk) == len(target_chunk):
                replacements.extend(
                    (source_word, target_word)
                    for source_word, target_word in zip(source_chunk, target_chunk)
                    if source_word != target_word
                )

    if not replacements:
        return []

    rules: list[CorrectionRule] = []
    seen: set[tuple[str, str]] = set()
    for phrase, replacement in replacements:
        if (phrase, replacement) in seen:
            continue
        seen.add((phrase, replacement))
        confidence = min(0.95, 0.58 + (len(phrase.split()) * 0.08))
        rules.append(CorrectionRule(phrase=phrase, replacement=replacement, confidence=confidence, source=source_label))
    return rules


def build_rules_from_calibration(attempts: Iterable[CalibrationAttempt]) -> list[CorrectionRule]:
    rules: list[CorrectionRule] = []
    seen: set[tuple[str, str]] = set()
    for attempt in attempts:
        for rule in _compile_rules(attempt.spoken_text, attempt.corrected_text, "speaker-calibration"):
            if (rule.phrase, rule.replacement) not in seen:
                seen.add((rule.phrase, rule.replacement))
                rules.append(rule)
    return rules


def build_rules_from_feedback(feedback: Iterable[Feedback], translations: dict[str, TranslationResult]) -> list[CorrectionRule]:
    rules: list[CorrectionRule] = []
    seen: set[tuple[str, str]] = set()
    for item in feedback:
        if item.accepted:
            continue
        translation = translations.get(item.translation_id)
        if not translation:
            continue
        for rule in _compile_rules(translation.received_text, item.corrected_text, "daily-feedback"):
            if (rule.phrase, rule.replacement) not in seen:
                seen.add((rule.phrase, rule.replacement))
                rules.append(rule)
    return rules


def create_model_state(label: str, source: str, rules: list[CorrectionRule]) -> ModelState:
    return ModelState(
        id=new_id("state"),
        label=label,
        created_at=utc_now(),
        rules=rules,
        source=source,
    )


def apply_rules(text: str, rules: Iterable[CorrectionRule]) -> tuple[str, list[CorrectionRule]]:
    corrected = _normalize(text)
    applied: list[CorrectionRule] = []

    for rule in sorted(rules, key=lambda item: item.confidence, reverse=True):
        pattern = re.compile(rf"\b{re.escape(rule.phrase)}\b", flags=re.IGNORECASE)
        if not pattern.search(corrected):
            continue
        corrected = pattern.sub(rule.replacement, corrected)
        applied.append(rule)

    return corrected, applied


def score_health(text: str, applied_rules: list[CorrectionRule]) -> float:
    words = _tokenize(text)
    if not words:
        return 0.0

    unique_applied = {rule.phrase for rule in applied_rules}
    density_penalty = min(0.62, len(unique_applied) / max(len(words), 1) * 1.8)
    length_bonus = min(0.08, len(words) / 200)
    return max(0.18, min(0.99, 0.92 - density_penalty + length_bonus))


def translate(text: str, model_state: ModelState) -> TranslationResult:
    corrected, applied = apply_rules(text, [*model_state.rules, *DEFAULT_RULES])
    health_score = score_health(text, applied)
    health = SpeakerHealth.CLEAR if health_score >= 0.8 else SpeakerHealth.NEEDS_CORRECTION

    if not applied:
        explanation = "Speech scored as clear; Tuvo used the default Gemma interpretation without speaker-specific corrections."
    elif model_state.source == "gemma-base":
        explanation = "Tuvo detected accent or articulation patterns and applied base Gemma correction rules."
    else:
        explanation = "Tuvo detected the calibrated speaker and used the current personalized Gemma state."

    return TranslationResult(
        id=new_id("tr"),
        received_text=_normalize(text),
        corrected_text=corrected,
        health=health,
        health_score=health_score,
        model_state_id=model_state.id,
        explanation=explanation,
        applied_rules=applied,
    )


def summarize_patterns(rules: Iterable[CorrectionRule]) -> list[dict[str, object]]:
    counter = Counter(rule.source for rule in rules)
    return [{"source": source, "count": count} for source, count in sorted(counter.items())]


def model_label_for_today() -> str:
    return f"Daily Gemma state - {datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
