from pathlib import Path

import pytest
import yaml
from app.analyzers.rules.engine import RuleEngineAnalyzer
from app.domain.aggregator import AggregatorConfig, aggregate_findings
from app.domain.normalizer import normalize_and_extract
from app.domain.verdict import AnalyzerResult, AnalyzerSource, AnalyzerStatus, Verdict

pytestmark = pytest.mark.unit

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _load_cases(filename: str) -> list[dict[str, str]]:
    data = yaml.safe_load((FIXTURES_DIR / filename).read_text(encoding="utf-8"))
    return list(data["cases"])


@pytest.mark.asyncio
async def test_rule_engine_detects_scam_fixtures() -> None:
    analyzer = RuleEngineAnalyzer()
    assert analyzer.rule_count >= 12
    cases = _load_cases("scam_messages.yaml")
    assert len(cases) >= 20

    for case in cases:
        normalized = normalize_and_extract(case["text"])
        findings = await analyzer.analyze(normalized)
        outcome = aggregate_findings(
            normalized_text_length=len(normalized.normalized_text),
            analyzer_results=[
                AnalyzerResult(
                    name=analyzer.name,
                    source=AnalyzerSource.RULES,
                    status=AnalyzerStatus.COMPLETED,
                    findings=tuple(findings),
                )
            ],
            config=AggregatorConfig(),
        )
        assert findings, f"Expected findings for scam fixture {case['id']}"
        assert outcome.verdict.value == case["expected_verdict"], (
            f"Fixture {case['id']} returned {outcome.verdict.value}, "
            f"expected {case['expected_verdict']}"
        )


@pytest.mark.asyncio
async def test_rule_engine_avoids_high_risk_false_positives_on_benign_fixtures() -> None:
    analyzer = RuleEngineAnalyzer()
    cases = _load_cases("benign_messages.yaml")
    assert len(cases) >= 15

    for case in cases:
        normalized = normalize_and_extract(case["text"])
        findings = await analyzer.analyze(normalized)
        outcome = aggregate_findings(
            normalized_text_length=len(normalized.normalized_text),
            analyzer_results=[
                AnalyzerResult(
                    name=analyzer.name,
                    source=AnalyzerSource.RULES,
                    status=AnalyzerStatus.COMPLETED,
                    findings=tuple(findings),
                )
            ],
            config=AggregatorConfig(),
        )
        assert outcome.verdict == Verdict.NO_OBVIOUS_RED_FLAGS, (
            f"False positive on benign fixture {case['id']}: "
            f"verdict={outcome.verdict.value}, findings={[f.indicator for f in findings]}"
        )
