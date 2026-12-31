# Purpose: Strict Pydantic v2 contracts for Agent 1 Stage A (PoA detection & gates) and Stage B (classification & page mapping).

from __future__ import annotations

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.state import BoundingBoxCitation


class GateCheckResult(BaseModel):
    signal_id: str  # e.g., "N1", "N2", "LK1", "C3"
    present: bool
    citations: List[BoundingBoxCitation] = Field(default_factory=list)
    rationale: str = ""


class Agent1DetectionOutput(BaseModel):
    lookalike_triggered: bool = False
    lookalike_details: List[GateCheckResult] = Field(default_factory=list)
    necessary_gates: List[GateCheckResult] = Field(default_factory=list)  # N1-N4
    supporting_signals: List[GateCheckResult] = Field(default_factory=list)  # C1-C11
    poa_detected: bool
    confidence: float = Field(ge=0.0, le=1.0)
    poa_category: Literal["healthcare", "financial", "combined", "other"] = "other"
    poa_subtype: Optional[str] = None
    section_page_map: Dict[str, List[int]] = Field(
        default_factory=dict,
        description="Maps field groups ('A', 'B', 'C', 'D') to relevant 1-indexed page numbers.",
    )
    stage_a_result: Literal["POA_CONFIRMED", "NOT_POA", "NEEDS_CORRECTION", "HITL_ESCALATED"]

