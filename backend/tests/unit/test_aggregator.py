import pytest
from app.domain.aggregator import AggregatorConfig, aggregate_findings
from app.domain.verdict import (
    AnalyzerResult,
    AnalyzerSource,
    AnalyzerStatus,
    Finding,
    Severity,
    Verdict,
)

pytestmark = pytest.mark.unit


def _finding(
    *,
    severity: Severity,
    confidence: float,
    source: AnalyzerSource = AnalyzerSource.RULES,
    indicator: str = "test_ind",
) -> Finding:
    return Finding(
        indicator=indicator,
        category="test",
        evidence="masked",
        severity=severity,
        confidence=confidence,
        explanation_key="exp.test",
        recommended_action_key="act.test",
        source=source,
    )


def test_unable_to_determine_when_text_too_short() -> None:
    res = aggregate_findings(
        normalized_text_length=3,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
            )
        ],
        config=AggregatorConfig(min_normalized_text_length=6),
    )
    assert res.verdict == Verdict.UNABLE_TO_DETERMINE


def test_unable_to_determine_when_low_ocr_or_all_analyzers_unavailable() -> None:
    low_ocr = aggregate_findings(
        normalized_text_length=40,
        ocr_confidence=0.35,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
            )
        ],
        config=AggregatorConfig(),
    )
    assert low_ocr.verdict == Verdict.UNABLE_TO_DETERMINE

    no_analyzers = aggregate_findings(
        normalized_text_length=40,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.ANALYZER_UNAVAILABLE,
                error_reason="timeout",
            )
        ],
        config=AggregatorConfig(),
    )
    assert no_analyzers.verdict == Verdict.UNABLE_TO_DETERMINE
    assert "text_rules (unavailable)" in no_analyzers.checks_not_performed


def test_high_risk_on_critical_or_two_independent_high_sources() -> None:
    critical = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
                findings=(_finding(severity=Severity.CRITICAL, confidence=0.85),),
            )
        ],
        config=AggregatorConfig(),
    )
    assert critical.verdict == Verdict.HIGH_RISK

    two_high = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
                findings=(
                    _finding(
                        severity=Severity.HIGH,
                        confidence=0.75,
                        source=AnalyzerSource.RULES,
                    ),
                ),
            ),
            AnalyzerResult(
                name="url_analyzer",
                source=AnalyzerSource.URL,
                status=AnalyzerStatus.COMPLETED,
                findings=(
                    _finding(
                        severity=Severity.HIGH,
                        confidence=0.75,
                        source=AnalyzerSource.URL,
                    ),
                ),
            ),
        ],
        config=AggregatorConfig(),
    )
    assert two_high.verdict == Verdict.HIGH_RISK


def test_looks_suspicious_and_ml_cap() -> None:
    # Even if ML reports CRITICAL, aggregator caps ML-only signal to LOOKS_SUSPICIOUS
    ml_only = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="ml",
                source=AnalyzerSource.ML,
                status=AnalyzerStatus.COMPLETED,
                findings=(
                    _finding(
                        severity=Severity.CRITICAL,
                        confidence=0.99,
                        source=AnalyzerSource.ML,
                    ),
                ),
            )
        ],
        config=AggregatorConfig(),
    )
    assert ml_only.verdict == Verdict.LOOKS_SUSPICIOUS

    weighted_medium = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
                findings=(
                    _finding(severity=Severity.MEDIUM, confidence=0.65, indicator="m1"),
                    _finding(severity=Severity.MEDIUM, confidence=0.65, indicator="m2"),
                ),
            )
        ],
        config=AggregatorConfig(),
    )
    assert weighted_medium.verdict == Verdict.LOOKS_SUSPICIOUS

    single_medium = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="url_intelligence",
                source=AnalyzerSource.URL,
                status=AnalyzerStatus.COMPLETED,
                findings=(_finding(severity=Severity.MEDIUM, confidence=0.65, indicator="m1"),),
            )
        ],
        config=AggregatorConfig(),
    )
    assert single_medium.verdict == Verdict.NO_OBVIOUS_RED_FLAGS

    medium_plus_low = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
                findings=(
                    _finding(severity=Severity.MEDIUM, confidence=0.70, indicator="m_urg"),
                    _finding(
                        severity=Severity.LOW,
                        confidence=0.70,
                        source=AnalyzerSource.URL,
                        indicator="l_http",
                    ),
                ),
            )
        ],
        config=AggregatorConfig(),
    )
    assert medium_plus_low.verdict == Verdict.NO_OBVIOUS_RED_FLAGS

    single_high = aggregate_findings(
        normalized_text_length=80,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
                findings=(_finding(severity=Severity.HIGH, confidence=0.85, indicator="h1"),),
            )
        ],
        config=AggregatorConfig(),
    )
    assert single_high.verdict == Verdict.LOOKS_SUSPICIOUS


def test_no_obvious_red_flags_when_empty() -> None:
    clean = aggregate_findings(
        normalized_text_length=50,
        analyzer_results=[
            AnalyzerResult(
                name="text_rules",
                source=AnalyzerSource.RULES,
                status=AnalyzerStatus.COMPLETED,
            )
        ],
        config=AggregatorConfig(),
    )
    assert clean.verdict == Verdict.NO_OBVIOUS_RED_FLAGS
    assert clean.checks_performed == ("text_rules",)
