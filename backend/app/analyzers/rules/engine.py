from pathlib import Path

from app.analyzers.rules.loader import CompiledRule, load_rules
from app.domain.entities import NormalizedInput
from app.domain.normalizer import redact_pii_in_fragment
from app.domain.verdict import AnalyzerSource, Finding, Severity


class RuleEngineAnalyzer:
    """Deterministic YAML-backed rule analyzer covering India-specific scam patterns."""

    name = "text_rules"
    source = AnalyzerSource.RULES

    def __init__(self, rules_path: Path | None = None) -> None:
        self._rules: list[CompiledRule] = load_rules(rules_path)

    @property
    def rule_count(self) -> int:
        return len(self._rules)

    async def analyze(self, normalized: NormalizedInput) -> list[Finding]:
        text = normalized.normalized_text
        if not text:
            return []

        match_targets = (
            (text, normalized.lowercased_text)
            if normalized.lowercased_text and normalized.lowercased_text != text
            else (text,)
        )

        has_contact_or_link = bool(normalized.urls or normalized.phones or normalized.upi_ids)
        findings: list[Finding] = []

        for compiled in self._rules:
            defn = compiled.definition
            if defn.requires_contact_or_link and not has_contact_or_link:
                continue

            matched_snippet: str | None = None
            matched_lang: str | None = None
            for target_text in match_targets:
                for lang, regex in compiled.compiled_patterns:
                    match = regex.search(target_text)
                    if match:
                        matched_snippet = match.group(0)
                        matched_lang = lang
                        break
                if matched_snippet is not None:
                    break

            if matched_snippet is None:
                continue

            confidence = defn.base_confidence
            severity = defn.severity
            benign_hit = any(
                b.search(target_text)
                for target_text in match_targets
                for b in compiled.compiled_benign
            )
            if benign_hit:
                confidence = max(0.15, round(confidence - defn.benign_penalty, 2))
                if severity == Severity.CRITICAL and confidence < 0.75:
                    severity = Severity.MEDIUM

            # Urgency plus an external phone/URL slightly reinforces confidence
            if not benign_hit and normalized.urgency_phrases and has_contact_or_link:
                confidence = min(0.99, round(confidence + 0.05, 2))

            if confidence < 0.25:
                continue

            findings.append(
                Finding(
                    indicator=defn.id,
                    category=defn.category,
                    evidence=redact_pii_in_fragment(matched_snippet),
                    severity=severity,
                    confidence=confidence,
                    explanation_key=defn.explanation_key,
                    recommended_action_key=defn.recommended_action_key,
                    source=self.source,
                    metadata={
                        "rule_id": defn.id,
                        "matched_lang": matched_lang,
                        "benign_dampened": benign_hit,
                    },
                )
            )

        return findings
