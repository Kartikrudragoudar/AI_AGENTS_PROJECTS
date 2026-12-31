# Purpose: Validates LLM outputs after each agent runs—ensuring no unmasked PII leaked back into model responses and that every extracted fact or legal finding carries valid [page_no, bbox] spatial proof.

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from app.core.pii_vault import PIIVaultService
from app.schemas.state import (
    BoundingBoxCitation,
    ExtractedFact,
    GuardrailEvent,
    PoACaseState,
    RuleFinding,
)


@dataclass
class OutputValidationResult:
    passed: bool
    errors: List[str] = field(default_factory=list)


class OutputGuard:
    """Post-LLM validator for PII leakage and spatial citation integrity."""

    def __init__(self, pii_vault: PIIVaultService | None = None) -> None:
        self.pii_vault = pii_vault

    @staticmethod
    def _validate_citations(
        citations: List[BoundingBoxCitation],
        page_count: int,
        label: str,
    ) -> List[str]:
        errors: List[str] = []
        if not citations:
            errors.append(f"{label}: missing bounding-box citation")
            return errors
        for idx, c in enumerate(citations):
            if c.page_no < 1 or (page_count > 0 and c.page_no > page_count):
                errors.append(f"{label}[{idx}]: page_no {c.page_no} out of bounds (1..{page_count})")
            x0, y0, x1, y1 = c.bbox
            if x1 <= x0 or y1 <= y0:
                errors.append(f"{label}[{idx}]: invalid bbox geometry {c.bbox}")
            if not c.verbatim_quote.strip():
                errors.append(f"{label}[{idx}]: empty verbatim_quote")
        return errors

    def check_pii_leak(self, case_id: str, serialized_output: str) -> List[str]:
        """Ensures raw PII stored in the vault did not leak into pre-rehydration LLM output."""
        if not self.pii_vault:
            return []
        vault = self.pii_vault._store.get(case_id)
        if not vault:
            return []
        leaks: List[str] = []
        for token, raw_val in vault.token_to_value.items():
            if len(raw_val) >= 4 and raw_val in serialized_output:
                leaks.append(f"Unmasked PII leaked for token {token}")
        return leaks

    def validate_facts(
        self,
        state: PoACaseState,
        stage: str,
        facts: List[ExtractedFact],
        require_citations: bool = True,
    ) -> OutputValidationResult:
        errors: List[str] = []
        for fact in facts:
            if fact.value is not None and require_citations:
                errors.extend(
                    self._validate_citations(fact.citations, state.page_count, f"fact:{fact.field_key}")
                )
            errors.extend(self.check_pii_leak(state.case_id, str(fact.value)))

        passed = len(errors) == 0
        state.guardrail_events.append(
            GuardrailEvent(
                stage=stage,
                guardrail="output_guard",
                action="passed" if passed else "flagged",
                detail="All extracted facts verified" if passed else "; ".join(errors[:5]),
            )
        )
        return OutputValidationResult(passed=passed, errors=errors)

    def validate_findings(
        self,
        state: PoACaseState,
        stage: str,
        findings: List[RuleFinding],
    ) -> OutputValidationResult:
        errors: List[str] = []
        for finding in findings:
            if not finding.is_deterministic and finding.status.value in {"PASS", "FAIL", "WARNING"}:
                errors.extend(
                    self._validate_citations(finding.citations, state.page_count, f"rule:{finding.rule_id}")
                )
            errors.extend(self.check_pii_leak(state.case_id, finding.rationale))

        passed = len(errors) == 0
        state.guardrail_events.append(
            GuardrailEvent(
                stage=stage,
                guardrail="output_guard",
                action="passed" if passed else "flagged",
                detail="All legal findings verified" if passed else "; ".join(errors[:5]),
            )
        )
        return OutputValidationResult(passed=passed, errors=errors)