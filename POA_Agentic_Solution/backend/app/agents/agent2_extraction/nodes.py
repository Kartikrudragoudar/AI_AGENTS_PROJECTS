# Purpose: LangGraph nodes for Agent 2—runs extraction on mapped pages, updates the searched_pages / unsearched_pages ledger, enforces OutputGuard (bbox + PII leak check) and CircuitBreaker (MAX 1 retry), and re-hydrates authorized PII tokens at Step 6.

from __future__ import annotations

from typing import Any, Callable, Dict, List

from app.agents.agent2_extraction.prompts import AGENT2_SYSTEM_PROMPT, build_agent2_user_prompt
from app.core.guardrails import CircuitBreaker, OutputGuard
from app.core.pii_vault import PIIVaultService
from app.schemas.agent2_models import Agent2ExtractionOutput
from app.schemas.rule_pack import RequiredFieldDef
from app.schemas.state import BoundingBoxCitation, ExtractedFact, PoACaseState


class Agent2Nodes:
    """LangGraph nodes for Agent 2 (Groups A–D Extraction + Step 6 Re-hydration)."""

    def __init__(
        self,
        llm_caller: Callable[[str, str], Dict[str, Any]] | None = None,
        output_guard: OutputGuard | None = None,
        pii_vault: PIIVaultService | None = None,
    ) -> None:
        self.llm_caller = llm_caller
        self.pii_vault = pii_vault or PIIVaultService()
        self.output_guard = output_guard or OutputGuard(pii_vault=self.pii_vault)

    def extract_facts_node(
        self,
        state: PoACaseState,
        required_fields: List[RequiredFieldDef],
    ) -> PoACaseState:
        """Extracts required fields (or Agent 3 gap fields) and updates the page ledger."""
        if state.requires_hitl or not state.poa_detected:
            return state

        masked_text = getattr(state, "masked_ocr_text", "") or ""
        gap_keys = list(state.extraction_gap_request or [])

        # Determine target pages: unsearched pages on loopback, otherwise Agent 1's page map
        if gap_keys and state.unsearched_pages:
            target_pages = list(state.unsearched_pages)
        else:
            mapped = {p for pages in state.section_page_map.values() for p in pages}
            target_pages = sorted(mapped) if mapped else list(range(1, max(state.page_count, 1) + 1))

        user_prompt = build_agent2_user_prompt(
            masked_ocr_text=masked_text,
            required_fields=required_fields,
            target_pages=target_pages,
            gap_field_keys=gap_keys or None,
        )

        if self.llm_caller is not None:
            raw_output = self.llm_caller(AGENT2_SYSTEM_PROMPT, user_prompt)
            output = Agent2ExtractionOutput.model_validate(raw_output)
        else:
            output = self._offline_stub_extract(required_fields, target_pages, gap_keys)

        # Validate spatial citations and ensure zero unmasked PII leaked
        guard_res = self.output_guard.validate_facts(
            state=state,
            stage="agent2_extraction",
            facts=output.facts,
            require_citations=True,
        )

        if not guard_res.passed or output.needs_crop_retry:
            can_retry = CircuitBreaker.consume_retry(
                state, stage="agent2_extraction", counter="retry_2_count"
            )
            if not can_retry:
                state.requires_hitl = True
                state.hitl_reason = (
                    f"Agent 2 validation failed after retry cap: {'; '.join(guard_res.errors[:3])}"
                )

        # Merge facts into shared state (upsert by field_key)
        existing_by_key = {f.field_key: f for f in state.extracted_facts}
        for fact in output.facts:
            existing_by_key[fact.field_key] = fact
        state.extracted_facts = list(existing_by_key.values())

        # Update page ledger
        searched = set(state.searched_pages) | set(output.pages_searched or target_pages)
        all_pages = set(range(1, max(state.page_count, 1) + 1))
        state.searched_pages = sorted(searched)
        state.unsearched_pages = sorted(all_pages - searched)
        state.extraction_gap_request = []

        return state

    def rehydrate_pii_node(self, state: PoACaseState) -> PoACaseState:
        """Step 6: Deterministically restores authorized PII tokens after OutputGuard passes."""
        if state.requires_hitl:
            return state

        for fact in state.extracted_facts:
            if isinstance(fact.value, str) and "[" in fact.value:
                fact.value = self.pii_vault.rehydrate_text(state.case_id, fact.value)
            for citation in fact.citations:
                if "[" in citation.verbatim_quote:
                    citation.verbatim_quote = self.pii_vault.rehydrate_text(
                        state.case_id, citation.verbatim_quote
                    )
        return state

    @staticmethod
    def _offline_stub_extract(
        required_fields: List[RequiredFieldDef],
        target_pages: List[int],
        gap_keys: List[str],
    ) -> Agent2ExtractionOutput:
        """Zero-cost fallback extractor for local development & offline pytest."""
        fields = (
            [f for f in required_fields if f.field_key in set(gap_keys)]
            if gap_keys
            else required_fields
        )
        page_no = target_pages[0] if target_pages else 1
        facts = [
            ExtractedFact(
                field_key=f.field_key,
                value=True if f.data_type == "boolean" else f"[MOCK_{f.field_key.upper()}]",
                group=f.group,
                confidence=0.9,
                citations=[
                    BoundingBoxCitation(
                        page_no=page_no,
                        bbox=[50.0, 100.0, 450.0, 130.0],
                        verbatim_quote=f"Stub evidence for {f.field_key}",
                    )
                ],
                is_verified=True,
            )
            for f in fields
        ]
        return Agent2ExtractionOutput(facts=facts, pages_searched=target_pages)