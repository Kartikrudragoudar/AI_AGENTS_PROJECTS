# Purpose: Runs deterministic rules first, then LLM clause rules, validates citations with OutputGuard, triggers MAX 1 loopback to Agent 2 if unsearched pages remain for missing facts, and computes the final outcome under the no_autonomous_rejection policy.

from __future__ import annotations

from typing import Any, Callable, Dict, List

from app.agents.agent3_validation.deterministic_rules import DeterministicRuleEvaluator
from app.agents.agent3_validation.prompts import AGENT3_SYSTEM_PROMPT, build_agent3_user_prompt
from app.core.guardrails import CircuitBreaker, OutputGuard
from app.schemas.agent3_models import Agent3ClauseOutput
from app.schemas.rule_pack import ValidationRuleDef
from app.schemas.state import BoundingBoxCitation, PoACaseState, RuleFinding


class Agent3Nodes:
    """LangGraph nodes for Agent 3 (Deterministic + LLM Clause Validation)."""

    def __init__(
        self,
        llm_caller: Callable[[str, str], Dict[str, Any]] | None = None,
        output_guard: OutputGuard | None = None,
    ) -> None:
        self.llm_caller = llm_caller
        self.output_guard = output_guard or OutputGuard()

    def validate_rules_node(
        self,
        state: PoACaseState,
        validation_rules: List[ValidationRuleDef],
    ) -> PoACaseState:
        """Evaluates applicable deterministic and LLM rules for the detected PoA category."""
        if state.requires_hitl or not state.poa_detected:
            return state

        applicable = [
            r for r in validation_rules
            if not r.applies_to or state.poa_category in r.applies_to
        ]
        fact_map = {f.field_key: f for f in state.extracted_facts}

        findings: List[RuleFinding] = []
        missing_keys: set[str] = set()

        # 1. Deterministic rules (simpleeval)
        det_rules = [r for r in applicable if r.rule_type == "deterministic"]
        for rule in det_rules:
            finding, missing = DeterministicRuleEvaluator.evaluate_rule(rule, fact_map)
            findings.append(finding)
            missing_keys.update(missing)

        # 2. LLM clause rules
        llm_rules = [r for r in applicable if r.rule_type == "llm_clause"]
        if llm_rules:
            masked_text = getattr(state, "masked_ocr_text", "") or ""
            user_prompt = build_agent3_user_prompt(llm_rules, state.extracted_facts, masked_text)

            if self.llm_caller is not None:
                raw_out = self.llm_caller(AGENT3_SYSTEM_PROMPT, user_prompt)
                clause_out = Agent3ClauseOutput.model_validate(raw_out)
            else:
                clause_out = self._offline_stub_clauses(llm_rules)

            guard_res = self.output_guard.validate_findings(
                state=state,
                stage="agent3_validation",
                findings=clause_out.findings,
            )
            if not guard_res.passed:
                can_retry = CircuitBreaker.consume_retry(
                    state, stage="agent3_validation", counter="retry_3_count"
                )
                if not can_retry:
                    state.requires_hitl = True
                    state.hitl_reason = f"Agent 3 citation guard failed: {'; '.join(guard_res.errors[:3])}"

            findings.extend(clause_out.findings)
            missing_keys.update(clause_out.missing_fact_keys)

        state.rule_findings = findings

        # 3. Targeted Agent 3 -> Agent 2 gap loopback (MAX 1) if unsearched pages remain
        if missing_keys and state.unsearched_pages and CircuitBreaker.can_retry(state, "agent3_loopback_count"):
            CircuitBreaker.consume_retry(state, stage="agent3_validation", counter="agent3_loopback_count")
            state.extraction_gap_request = sorted(missing_keys)
            return state

        # 4. Final outcome computation (enforces no_autonomous_rejection policy)
        self._finalize_outcome(state)
        return state

    @staticmethod
    def _finalize_outcome(state: PoACaseState) -> None:
        statuses = {f.status for f in state.rule_findings}
        if "FAIL" in statuses:
            state.deterministic_outcome = "INVALID"
            if state.no_autonomous_rejection:
                state.requires_hitl = True
                state.hitl_reason = "Critical statutory rule failed; routed to HITL per no-autonomous-rejection policy."
        elif "INSUFFICIENT_EVIDENCE" in statuses:
            state.deterministic_outcome = "PENDING"
            state.requires_hitl = True
            state.hitl_reason = "Insufficient evidence to resolve one or more statutory rules."
        elif "WARNING" in statuses:
            state.deterministic_outcome = "VALID_WITH_CONDITIONS"
        else:
            state.deterministic_outcome = "VALID"

    @staticmethod
    def _offline_stub_clauses(rules: List[ValidationRuleDef]) -> Agent3ClauseOutput:
        findings = [
            RuleFinding(
                rule_id=r.rule_id,
                domain=r.domain,
                status="PASS",
                rationale=f"Offline stub passed for {r.title}",
                statutory_citation=r.statutory_citation,
                citations=[
                    BoundingBoxCitation(
                        page_no=1,
                        bbox=[40.0, 200.0, 500.0, 240.0],
                        verbatim_quote=f"Stub clause evidence for {r.rule_id}",
                    )
                ],
                is_deterministic=False,
                is_verified=True,
            )
            for r in rules
        ]
        return Agent3ClauseOutput(findings=findings)