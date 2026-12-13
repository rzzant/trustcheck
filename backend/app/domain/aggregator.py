from dataclasses import dataclass

from app.domain.verdict import (
    AnalyzerResult,
    AnalyzerSource,
    AnalyzerStatus,
    Finding,
    Severity,
    Verdict,
)


@dataclass(frozen=True, slots=True)
class AggregatorConfig:
    """Thresholds injected from settings so verdict boundaries are config-driven."""

    min_normalized_text_length: int = 6
    min_ocr_confidence: float = 0.60
    high_risk_confidence_threshold: float = 0.80
    suspicious_medium_weight_threshold: float = 0.75
    medium_severity_weight: float = 0.6
    low_severity_weight: float = 0.2


@dataclass(frozen=True, slots=True)
class AggregationOutcome:
    """Deterministic verdict output before human-readable explanation rendering."""

    verdict: Verdict
    findings: tuple[Finding, ...]
    checks_performed: tuple[str, ...]
    checks_not_performed: tuple[str, ...]


def _effective_severity(finding: Finding) -> Severity:
    """Enforce invariant: ML alone can reach at most LOOKS_SUSPICIOUS (high/medium)."""
    if finding.source == AnalyzerSource.ML and finding.severity == Severity.CRITICAL:
        return Severity.HIGH
    return finding.severity


def aggregate_findings(
    *,
    normalized_text_length: int,
    analyzer_results: list[AnalyzerResult],
    config: AggregatorConfig,
    ocr_confidence: float | None = None,
    planned_not_performed: tuple[str, ...] = (),
) -> AggregationOutcome:
    """Deterministically combine analyzer outputs into a Verdict and ordered Findings."""
    checks_performed: list[str] = []
    checks_not_performed: list[str] = list(planned_not_performed)
    all_findings: list[Finding] = []
    completed_count = 0

    for res in analyzer_results:
        if res.status == AnalyzerStatus.COMPLETED:
            completed_count += 1
            checks_performed.append(res.name)
            all_findings.extend(res.findings)
        elif res.status == AnalyzerStatus.ANALYZER_UNAVAILABLE:
            checks_not_performed.append(f"{res.name} (unavailable)")
        else:
            checks_not_performed.append(f"{res.name} (not_checked)")

    # Sort findings by severity desc, confidence desc for consistent UI presentation
    severity_rank = {
        Severity.CRITICAL: 4,
        Severity.HIGH: 3,
        Severity.MEDIUM: 2,
        Severity.LOW: 1,
    }
    ordered_findings = tuple(
        sorted(
            all_findings,
            key=lambda f: (severity_rank[_effective_severity(f)], f.confidence),
            reverse=True,
        )
    )

    if normalized_text_length < config.min_normalized_text_length:
        return AggregationOutcome(
            verdict=Verdict.UNABLE_TO_DETERMINE,
            findings=ordered_findings,
            checks_performed=tuple(checks_performed),
            checks_not_performed=tuple(checks_not_performed),
        )

    if ocr_confidence is not None and ocr_confidence < config.min_ocr_confidence:
        return AggregationOutcome(
            verdict=Verdict.UNABLE_TO_DETERMINE,
            findings=ordered_findings,
            checks_performed=tuple(checks_performed),
            checks_not_performed=tuple(checks_not_performed),
        )

    if completed_count == 0:
        return AggregationOutcome(
            verdict=Verdict.UNABLE_TO_DETERMINE,
            findings=ordered_findings,
            checks_performed=tuple(checks_performed),
            checks_not_performed=tuple(checks_not_performed),
        )

    # Evaluate HIGH_RISK conditions
    has_strong_critical = any(
        _effective_severity(f) == Severity.CRITICAL
        and f.confidence >= config.high_risk_confidence_threshold
        for f in ordered_findings
    )
    high_sources = {
        f.source
        for f in ordered_findings
        if _effective_severity(f) in (Severity.HIGH, Severity.CRITICAL)
        and f.source != AnalyzerSource.ML
    }
    if has_strong_critical or len(high_sources) >= 2:
        return AggregationOutcome(
            verdict=Verdict.HIGH_RISK,
            findings=ordered_findings,
            checks_performed=tuple(checks_performed),
            checks_not_performed=tuple(checks_not_performed),
        )

    # Evaluate LOOKS_SUSPICIOUS conditions
    has_high = any(
        _effective_severity(f) in (Severity.HIGH, Severity.CRITICAL) for f in ordered_findings
    )
    weighted_sum = 0.0
    for f in ordered_findings:
        sev = _effective_severity(f)
        if sev == Severity.MEDIUM:
            weighted_sum += config.medium_severity_weight * f.confidence
        elif sev == Severity.LOW:
            weighted_sum += config.low_severity_weight * f.confidence

    if has_high or weighted_sum >= config.suspicious_medium_weight_threshold:
        return AggregationOutcome(
            verdict=Verdict.LOOKS_SUSPICIOUS,
            findings=ordered_findings,
            checks_performed=tuple(checks_performed),
            checks_not_performed=tuple(checks_not_performed),
        )

    return AggregationOutcome(
        verdict=Verdict.NO_OBVIOUS_RED_FLAGS,
        findings=ordered_findings,
        checks_performed=tuple(checks_performed),
        checks_not_performed=tuple(checks_not_performed),
    )
