# Purpose: Implements the exact endpoints consumed by frontend/src/lib/apiClient.ts—listing packs, saving drafts, Maker-Checker publishing, and running the SandboxRunnerModal dry-run against the live 3-agent graph.

from __future__ import annotations

from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.agents.supervisor_graph import build_supervisor_graph
from app.core.rule_repository import rule_repo
from app.schemas.rule_pack import JurisdictionRulePack
from app.schemas.state import PoACaseState

router = APIRouter(prefix="/rules", tags=["Rule Studio"])


class SandboxRunRequest(BaseModel):
    rule_pack: JurisdictionRulePack
    sample_case_id: str
    sample_text: str = (
        "POWER OF ATTORNEY. I, [PERSON_1], hereby appoint [PERSON_2] as my "
        "attorney-in-fact for property and financial matters with e-Stamp certificate."
    )


class SandboxRunResponse(BaseModel):
    passed: bool
    deterministic_outcome: str | None
    requires_hitl: bool
    findings: List[Dict[str, Any]]


@router.get("/packs", response_model=List[JurisdictionRulePack])
def list_rule_packs() -> List[JurisdictionRulePack]:
    return rule_repo.list_all()


@router.post("/packs", response_model=JurisdictionRulePack)
def save_draft_rule_pack(pack: JurisdictionRulePack) -> JurisdictionRulePack:
    return rule_repo.save_draft(pack)


@router.post("/packs/{pack_id}/publish", response_model=JurisdictionRulePack)
def publish_rule_pack(pack_id: str) -> JurisdictionRulePack:
    try:
        return rule_repo.publish(pack_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/packs/sandbox", response_model=SandboxRunResponse)
def run_sandbox_dry_run(payload: SandboxRunRequest) -> SandboxRunResponse:
    """Executes the full 3-agent graph on a draft Rule Pack without persisting state."""
    graph = build_supervisor_graph(payload.rule_pack)
    initial_state = PoACaseState(
        case_id=payload.sample_case_id,
        tenant_id="sandbox",
        jurisdiction=payload.rule_pack.pack_id,
        page_count=2,
        masked_ocr_text=payload.sample_text,
    )
    final_state = PoACaseState.model_validate(graph.invoke(initial_state))
    findings_dump = [f.model_dump() for f in final_state.rule_findings]
    passed = (not final_state.requires_hitl) and final_state.deterministic_outcome in {
        "VALID",
        "VALID_WITH_CONDITIONS",
    }
    return SandboxRunResponse(
        passed=passed,
        deterministic_outcome=final_state.deterministic_outcome,
        requires_hitl=final_state.requires_hitl,
        findings=findings_dump,
    )