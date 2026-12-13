import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

from app.domain.verdict import Severity


class RuleDefinition(BaseModel):
    """Schema-validated YAML rule entry."""

    id: str = Field(min_length=3, max_length=64)
    category: str = Field(min_length=3, max_length=64)
    severity: Severity
    base_confidence: float = Field(ge=0.0, le=1.0)
    explanation_key: str = Field(min_length=3, max_length=128)
    recommended_action_key: str = Field(min_length=3, max_length=128)
    patterns: dict[str, list[str]] = Field(min_length=1)
    benign_context: list[str] = Field(default_factory=list)
    benign_penalty: float = Field(default=0.45, ge=0.0, le=1.0)
    requires_contact_or_link: bool = False

    @field_validator("patterns")
    @classmethod
    def _validate_patterns(cls, patterns: dict[str, list[str]]) -> dict[str, list[str]]:
        if not any(patterns.values()):
            raise ValueError("Rule must define at least one regex pattern")
        for lang, regex_list in patterns.items():
            for raw_regex in regex_list:
                try:
                    re.compile(raw_regex, re.IGNORECASE | re.UNICODE)
                except re.error as exc:
                    raise ValueError(
                        f"Invalid regex in language '{lang}': {raw_regex} ({exc})"
                    ) from exc
        return patterns

    @field_validator("benign_context")
    @classmethod
    def _validate_benign(cls, patterns: list[str]) -> list[str]:
        for raw_regex in patterns:
            try:
                re.compile(raw_regex, re.IGNORECASE | re.UNICODE)
            except re.error as exc:
                raise ValueError(f"Invalid benign_context regex '{raw_regex}': {exc}") from exc
        return patterns


class CompiledRule:
    """Pre-compiled regex patterns for fast per-request evaluation."""

    def __init__(self, definition: RuleDefinition) -> None:
        self.definition = definition
        self.compiled_patterns: list[tuple[str, re.Pattern[str]]] = [
            (lang, re.compile(pattern, re.IGNORECASE | re.UNICODE))
            for lang, regex_list in definition.patterns.items()
            for pattern in regex_list
        ]
        self.compiled_benign: list[re.Pattern[str]] = [
            re.compile(pattern, re.IGNORECASE | re.UNICODE) for pattern in definition.benign_context
        ]


def load_rules(rules_path: Path | None = None) -> list[CompiledRule]:
    """Load, validate, and pre-compile YAML scam detection rules."""
    path = rules_path or Path(__file__).with_name("scam_rules.yaml")
    raw_data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw_data, dict) or "rules" not in raw_data:
        raise ValueError(f"Invalid rules YAML structure in {path}")

    seen_ids: set[str] = set()
    compiled: list[CompiledRule] = []
    for item in raw_data["rules"]:
        rule = RuleDefinition.model_validate(item)
        if rule.id in seen_ids:
            raise ValueError(f"Duplicate rule id '{rule.id}' in {path}")
        seen_ids.add(rule.id)
        compiled.append(CompiledRule(rule))
    return compiled
