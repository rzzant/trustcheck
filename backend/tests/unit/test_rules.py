from pathlib import Path

import pytest
import yaml
from app.analyzers.rules.engine import RuleEngineAnalyzer
from app.analyzers.url.analyzer import URLIntelligenceAnalyzer
from app.domain.aggregator import AggregatorConfig, aggregate_findings
from app.domain.normalizer import normalize_and_extract
from app.domain.verdict import AnalyzerResult, AnalyzerSource, AnalyzerStatus, Verdict
from app.infra.llm.template_provider import TemplateExplanationProvider

pytestmark = pytest.mark.unit

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _load_cases(filename: str) -> list[dict[str, str]]:
    data = yaml.safe_load((FIXTURES_DIR / filename).read_text(encoding="utf-8"))
    return list(data["cases"])


@pytest.mark.asyncio
async def test_rule_engine_detects_scam_fixtures() -> None:
    analyzer = RuleEngineAnalyzer()
    url_analyzer = URLIntelligenceAnalyzer(enable_network_probe=False)
    assert analyzer.rule_count >= 12
    cases = _load_cases("scam_messages.yaml")
    assert len(cases) >= 30

    for case in cases:
        normalized = normalize_and_extract(case["text"])
        findings = await analyzer.analyze(normalized)
        url_findings = await url_analyzer.analyze(normalized)
        outcome = aggregate_findings(
            normalized_text_length=len(normalized.normalized_text),
            analyzer_results=[
                AnalyzerResult(
                    name=analyzer.name,
                    source=AnalyzerSource.RULES,
                    status=AnalyzerStatus.COMPLETED,
                    findings=tuple(findings),
                ),
                AnalyzerResult(
                    name=url_analyzer.name,
                    source=AnalyzerSource.URL,
                    status=AnalyzerStatus.COMPLETED,
                    findings=tuple(url_findings),
                ),
            ],
            config=AggregatorConfig(),
        )
        assert outcome.findings, f"Expected findings for scam fixture {case['id']}"
        assert outcome.verdict.value == case["expected_verdict"], (
            f"Fixture {case['id']} returned {outcome.verdict.value}, "
            f"expected {case['expected_verdict']}"
        )


@pytest.mark.asyncio
async def test_rule_engine_avoids_high_risk_false_positives_on_benign_fixtures() -> None:
    analyzer = RuleEngineAnalyzer()
    url_analyzer = URLIntelligenceAnalyzer(enable_network_probe=False)
    cases = _load_cases("benign_messages.yaml")
    assert len(cases) >= 20

    for case in cases:
        normalized = normalize_and_extract(case["text"])
        findings = await analyzer.analyze(normalized)
        url_findings = await url_analyzer.analyze(normalized)
        outcome = aggregate_findings(
            normalized_text_length=len(normalized.normalized_text),
            analyzer_results=[
                AnalyzerResult(
                    name=analyzer.name,
                    source=AnalyzerSource.RULES,
                    status=AnalyzerStatus.COMPLETED,
                    findings=tuple(findings),
                ),
                AnalyzerResult(
                    name=url_analyzer.name,
                    source=AnalyzerSource.URL,
                    status=AnalyzerStatus.COMPLETED,
                    findings=tuple(url_findings),
                ),
            ],
            config=AggregatorConfig(),
        )
        assert outcome.verdict == Verdict.NO_OBVIOUS_RED_FLAGS, (
            f"False positive on benign fixture {case['id']}: "
            f"verdict={outcome.verdict.value}, findings={[f.indicator for f in outcome.findings]}"
        )


@pytest.mark.asyncio
async def test_all_rules_have_multilingual_explanations_and_actions() -> None:
    analyzer = RuleEngineAnalyzer()
    provider = TemplateExplanationProvider()
    for lang in ("en", "hi", "hinglish"):
        rendered_unable = await provider.render(
            verdict=Verdict.UNABLE_TO_DETERMINE,
            findings=(),
            checks_performed=("text_rules",),
            checks_not_performed=(),
            language=lang,
        )
        assert rendered_unable.explanation
        assert rendered_unable.explanation != rendered_unable.headline

    for case in _load_cases("scam_messages.yaml"):
        normalized = normalize_and_extract(case["text"])
        findings = tuple(await analyzer.analyze(normalized))
        if not findings:
            continue
        for lang in ("en", "hi", "hinglish"):
            rendered = await provider.render(
                verdict=Verdict.HIGH_RISK,
                findings=findings,
                checks_performed=("text_rules",),
                checks_not_performed=(),
                language=lang,
            )
            for finding in findings:
                assert rendered.finding_explanations[finding.indicator] != (
                    "Suspicious pattern detected in the submitted message."
                )
