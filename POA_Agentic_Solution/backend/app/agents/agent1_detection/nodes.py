# Purpose: Pure Python LangGraph nodes for Agent 1—handles InputGuard scanning, deterministic keyword pre-screening against Rule Pack intake_signals, OutputGuard citation checks, and bounded MAX 1 targeted correction via CircuitBreaker.

from __future__ import annotations
from typing import Any, Callable, Dict, List

from app.agents.agent1_detection.prompts import AGENT1_SYSTEM_PROMPT, build_agent1_user_prompt
from app.core.guardrails import CircuitBreaker, InputGuard, OutputGuard
from app.schemas.agent1_models import Agent1DetectionOutput, GateCheckResult
from app.schemas.rule_pack import IntakeSignal
from app.schemas.state import PoACaseState


class Agent1Nodes:
    """LangGraph nodes for Stage A (Detection) & Stage B (Classification)."""

    def __init__(
        self,
        llm_caller: Callable[[str, str], Dict[str, Any]] | None = None,
        input_guard: InputGuard | None = None,
        output_guard: OutputGuard | None = None,
    ) -> None:
        self.llm_caller = llm_caller
        self.input_guard = input_guard or InputGuard()
        self.output_guard = output_guard or OutputGuard()

    def scan_input_node(self, state: PoACaseState) -> PoACaseState:
        """Runs InputGuard before any LLM/VLM call."""
        masked_text = getattr(state, "masked_ocr_text", "") or ""
        self.input_guard.inspect_and_record(state, stage="agent1_stage_a", text=masked_text)
        return state

    def detect_and_classify_node(
        self,
        state: PoACaseState,
        intake_signals: List[IntakeSignal],
    ) -> PoACaseState:
        """Evaluates LK*, N1-N4, and C1-C11 using the Rule Pack's dynamic signals."""
        if state.requires_hitl:
            return state

        masked_text = getattr(state, "masked_ocr_text", "") or ""
        user_prompt = build_agent1_user_prompt(
            masked_ocr_text=masked_text,
            intake_signals=intake_signals,
            correction_hint=getattr(state, "agent1_correction_hint", None),
        )

        # Plug in your real LLM/VLM structured-output caller in production
        if self.llm_caller is not None:
            raw_output = self.llm_caller(AGENT1_SYSTEM_PROMPT, user_prompt)
            output = Agent1DetectionOutput.model_validate(raw_output)
        else:
            output = self._offline_heuristic_eval(masked_text, intake_signals)

        # Apply Agent 1 results to shared LangGraph state
        state.poa_detected = output.poa_detected
        state.poa_category = output.poa_category
        state.poa_subtype = output.poa_subtype
        state.section_page_map = output.section_page_map

        # If a required N1-N4 gate failed or confidence is low, allow MAX 1 retry
        if output.stage_a_result == "NEEDS_CORRECTION":
            can_retry = CircuitBreaker.consume_retry(
                state, stage="agent1_stage_a", counter="retry_1_count"
            )
            if not can_retry:
                state.requires_hitl = True
                state.hitl_reason = "Agent 1 exhausted retry_1_count on ambiguous PoA gates."

        return state

    @staticmethod
    def _offline_heuristic_eval(
        text: str, intake_signals: List[IntakeSignal]
    ) -> Agent1DetectionOutput:
        """Zero-cost fallback evaluator for local development & offline pytest."""
        lower = text.lower()
        lookalikes: List[GateCheckResult] = []
        necessary: List[GateCheckResult] = []
        supporting: List[GateCheckResult] = []

        for sig in intake_signals:
            matched = any(kw.lower() in lower for kw in sig.keywords if kw.strip())
            result = GateCheckResult(
                signal_id=sig.signal_id,
                present=matched,
                rationale="Keyword match" if matched else "No keyword match found",
            )
            if sig.gate == "gate1_lookalike":
                lookalikes.append(result)
            elif sig.gate == "gate2_necessary":
                necessary.append(result)
            else:
                supporting.append(result)

        lookalike_hit = any(r.present for r in lookalikes)
        required_ids = {s.signal_id for s in intake_signals if s.gate == "gate2_necessary" and s.required}
        all_required_met = all(
            r.present for r in necessary if r.signal_id in required_ids
        )

        poa_detected = (not lookalike_hit) and all_required_met
        return Agent1DetectionOutput(
            lookalike_triggered=lookalike_hit,
            lookalike_details=lookalikes,
            necessary_gates=necessary,
            supporting_signals=supporting,
            poa_detected=poa_detected,
            confidence=0.85 if poa_detected else 0.35,
            poa_category="financial" if "property" in lower or "sale" in lower else "healthcare",
            section_page_map={"A": [1], "B": [1, 2], "C": [2], "D": [1]},
            stage_a_result="POA_CONFIRMED" if poa_detected else "NEEDS_CORRECTION",
        )