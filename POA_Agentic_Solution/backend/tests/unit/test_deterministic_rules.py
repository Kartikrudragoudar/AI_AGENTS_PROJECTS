# Purpose: Verifies DeterministicRuleEvaluator (simpleeval) across PASS, FAIL (critical), WARNING, and INSUFFICIENT_EVIDENCE outcomes.

from __future__ import annotations

from typing import cast

from app.agents.agent3_validation.deterministic_rules import DeterministicRuleEvaluator
from app.schemas.rule_pack import LegalDomain, PoACategory, RuleType, ValidationRuleDef
from app.schemas.state import BoundingBoxCitation, ExtractedFact


def _fact(key: str, value: object) -> ExtractedFact:
    return ExtractedFact(
        field_key=key,
        value=value,
        group="D",
        confidence=0.95,
        citations=[
            BoundingBoxCitation(
                page_no=1,
                bbox=[10.0, 10.0, 200.0, 40.0],
                verbatim_quote=f"{key}={value}",
            )
        ],
        is_verified=True,
    )


def _rule(expression: str, severity: str = "critical", req: list[str] | None = None) -> ValidationRuleDef:
    return ValidationRuleDef(
        rule_id="IN-KA-D-001",
        domain=cast(LegalDomain, "D"),
        rule_type=cast(RuleType, "deterministic"),
        severity=severity,  # type: ignore[arg-type]
        title="e-Stamp Mandatory",
        description="Checks e-Stamp presence.",
        statutory_citation="Karnataka Stamp Act 1957, Art. 41",
        applies_to=[cast(PoACategory, "financial"), cast(PoACategory, "combined")],
        required_fact_keys=req or ["estamp_certificate_present"],
        expression=expression,
    )


def test_deterministic_rule_pass() -> None:
    rule = _rule("estamp_certificate_present == True")
    finding, missing = DeterministicRuleEvaluator.evaluate_rule(
        rule, {"estamp_certificate_present": _fact("estamp_certificate_present", True)}
    )
    assert finding.status == "PASS"
    assert missing == []


def test_deterministic_rule_critical_fail() -> None:
    rule = _rule("estamp_certificate_present == True", severity="critical")
    finding, _ = DeterministicRuleEvaluator.evaluate_rule(
        rule, {"estamp_certificate_present": _fact("estamp_certificate_present", False)}
    )
    assert finding.status == "FAIL"


def test_deterministic_rule_warning_fail() -> None:
    rule = _rule("int(witness_count) >= 2", severity="warning", req=["witness_count"])
    finding, _ = DeterministicRuleEvaluator.evaluate_rule(
        rule, {"witness_count": _fact("witness_count", 1)}
    )
    assert finding.status == "WARNING"


def test_deterministic_rule_missing_fact() -> None:
    rule = _rule("estamp_certificate_present == True")
    finding, missing = DeterministicRuleEvaluator.evaluate_rule(rule, {})
    assert finding.status == "INSUFFICIENT_EVIDENCE"
    assert missing == ["estamp_certificate_present"]