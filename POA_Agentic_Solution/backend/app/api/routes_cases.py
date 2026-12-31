# Purpose: Evaluates a PoA case through the full PII masking → 3-Agent Supervisor Graph pipeline using the active jurisdiction Rule Pack.

from __future__ import annotations

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.supervisor_graph import build_supervisor_graph
from app.core.pii_vault import PIIVaultService
from app.core.rule_repository import rule_repo
from app.schemas.state import PoACaseState

router = APIRouter(prefix="/cases", tags=["Cases"])
_pii_vault = PIIVaultService()


class CaseEvaluateRequest(BaseModel):
    case_id: str
    tenant_id: str = "default"
    pack_id: str = "IN-KA"
    raw_ocr_text: str
    page_count: int = Field(default=1, ge=1)


class CaseEvaluateResponse(BaseModel):
    case_id: str
    poa_detected: bool
    poa_category: Optional[str]
    deterministic_outcome: Optional[str]
    requires_hitl: bool
    hitl_reason: Optional[str]
    extracted_facts: List[Dict[str, Any]]
    rule_findings: List[Dict[str, Any]]
    guardrail_events: List[Dict[str, Any]]


@router.post("/evaluate", response_model=CaseEvaluateResponse)
def evaluate_case(payload: CaseEvaluateRequest) -> CaseEvaluateResponse:
    pack = rule_repo.get(payload.pack_id)
    if not pack:
        raise HTTPException(status_code=404, detail=f"Rule pack '{payload.pack_id}' not found.")

    masked_text, _ = _pii_vault.mask_text(payload.case_id, payload.raw_ocr_text)
    graph = build_supervisor_graph(pack)

    initial_state = PoACaseState(
        case_id=payload.case_id,
        tenant_id=payload.tenant_id,
        jurisdiction=pack.pack_id,
        page_count=payload.page_count,
        masked_ocr_text=masked_text,
    )
    final_state = PoACaseState.model_validate(graph.invoke(initial_state))

    return CaseEvaluateResponse(
        case_id=final_state.case_id,
        poa_detected=final_state.poa_detected,
        poa_category=final_state.poa_category,
        deterministic_outcome=final_state.deterministic_outcome,
        requires_hitl=final_state.requires_hitl,
        hitl_reason=final_state.hitl_reason,
        extracted_facts=[f.model_dump() for f in final_state.extracted_facts],
        rule_findings=[f.model_dump() for f in final_state.rule_findings],
        guardrail_events=[g.model_dump() for g in final_state.guardrail_events],
    )