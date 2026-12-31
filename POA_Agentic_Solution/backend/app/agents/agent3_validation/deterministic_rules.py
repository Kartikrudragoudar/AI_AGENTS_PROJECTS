# Purpose: Evaluates rule_type == "deterministic" rules safely using simpleeval (zero eval(), zero prompt-injection surface) against Agent 2's extracted facts.

from __future__ import annotations

from typing import Any, Dict, List, Tuple
from simpleeval import InvalidExpression, SimpleEval

from app.schemas.rule_pack import ValidationRuleDef
from app.schemas.state import ExtractedFact, RuleFinding


class DeterministicRuleEvaluator:
    """Sandboxed simpleeval engine for objective statutory rules (Domains A–R)."""

    SAFE_FUNCTIONS = {
        "int": int,
        "float": float,
        "str": str,
        "bool": bool,
        "len": len,
    }

    @classmethod
    def evaluate_rule(
        cls,
        rule: ValidationRuleDef,
        fact_map: Dict[str, ExtractedFact],
    ) -> Tuple[RuleFinding, List[str]]:
        """Returns (RuleFinding, missing_fact_keys)."""
        missing = [
            key
            for key in rule.required_fact_keys
            if key not in fact_map or fact_map[key].value is None
        ]
        if missing:
            return (
                RuleFinding(
                    rule_id=rule.rule_id,
                    domain=rule.domain,
                    status="INSUFFICIENT_EVIDENCE",
                    rationale=f"Missing required facts for deterministic check: {', '.join(missing)}",
                    statutory_citation=rule.statutory_citation,
                    citations=[],
                    is_deterministic=True,
                    is_verified=True,
                ),
                missing,
            )

        names: Dict[str, Any] = {k: fact_map[k].value for k in rule.required_fact_keys}
        citations = [
            c
            for k in rule.required_fact_keys
            for c in fact_map[k].citations
        ]

        evaluator = SimpleEval(functions=cls.SAFE_FUNCTIONS, names=names)
        try:
            passed = bool(evaluator.eval(rule.expression or "False"))
        except (InvalidExpression, TypeError, ValueError, ZeroDivisionError) as exc:
            return (
                RuleFinding(
                    rule_id=rule.rule_id,
                    domain=rule.domain,
                    status="INSUFFICIENT_EVIDENCE",
                    rationale=f"Expression evaluation error: {exc}",
                    statutory_citation=rule.statutory_citation,
                    citations=citations,
                    is_deterministic=True,
                    is_verified=False,
                ),
                [],
            )

        if passed:
            status = "PASS"
            rationale = f"Deterministic check passed: {rule.expression}"
        else:
            status = "FAIL" if rule.severity == "critical" else "WARNING"
            rationale = f"Deterministic check failed ({rule.severity}): {rule.title}"

        return (
            RuleFinding(
                rule_id=rule.rule_id,
                domain=rule.domain,
                status=status,
                rationale=rationale,
                statutory_citation=rule.statutory_citation,
                citations=citations,
                is_deterministic=True,
                is_verified=True,
            ),
            [],
        )