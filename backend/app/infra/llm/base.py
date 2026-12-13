from dataclasses import dataclass
from typing import Protocol

from app.domain.verdict import Finding, Verdict


@dataclass(frozen=True, slots=True)
class RenderedExplanation:
    """Human-readable explanation produced strictly from structured verdict + findings."""

    headline: str
    explanation: str
    finding_explanations: dict[str, str]
    next_steps: tuple[str, ...]
    disclaimer: str


class ExplanationProvider(Protocol):
    """Provider-agnostic interface for rendering structured evidence into plain language."""

    async def render(
        self,
        *,
        verdict: Verdict,
        findings: tuple[Finding, ...],
        checks_performed: tuple[str, ...],
        checks_not_performed: tuple[str, ...],
        language: str,
    ) -> RenderedExplanation:
        """Render headline, summary, per-finding explanation, and <=3 safe next steps."""
        ...
