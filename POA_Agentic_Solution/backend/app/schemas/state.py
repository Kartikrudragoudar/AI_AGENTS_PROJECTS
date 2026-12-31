from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class FindingStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"
    NA = "NA"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class DeterministicOutcome(str, Enum):
    VALID = "VALID"
    VALID_WITH_CONDITIONS = "VALID_WITH_CONDITIONS"
    PENDING = "PENDING"
    INVALID = "INVALID"


class EscalationTier(str, Enum):
    PARALEGAL = "paralegal"
    ATTORNEY = "attorney"


class BoundingBoxCitation(BaseModel):
    """Spatial proof linking every extracted fact or finding back to a PDF coordinate."""
    page_no: int = Field(..., ge=1)
    bbox: List[float] = Field(..., min_length=4, max_length=4, description="[x0, y0, x1, y1]")
    verbatim_quote: str
    crop_uri: Optional[str] = None  # S3/MinIO key for optional 600 DPI crop


class ExtractedFact(BaseModel):
    field_key: str
    value: Any = None
    group: str
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    citations: List[BoundingBoxCitation] = Field(default_factory=list)
    missing_reason: Optional[str] = None
    is_verified: bool = False


class RuleFinding(BaseModel):
    rule_id: str
    domain: str
    status: FindingStatus
    rationale: str
    statutory_citation: str
    citations: List[BoundingBoxCitation] = Field(default_factory=list)
    is_deterministic: bool = False
    is_verified: bool = False


class GuardrailEvent(BaseModel):
    """Tracks runtime guardrail actions (prompt injection blocks, PII redactions, token limits)."""
    stage: str
    guardrail: Literal["input_guard", "pii_vault", "output_guard", "circuit_breaker"]
    action: Literal["passed", "masked", "flagged", "blocked"]
    detail: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditEntry(BaseModel):
    """Append-only governance entry mapped to exact model, prompt hash, and rule version."""
    node: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_version: Optional[str] = None
    prompt_hash: Optional[str] = None
    rule_version_id: Optional[str] = None
    summary: str


class PoACaseState(BaseModel):
    """Master LangGraph state shared across Agent 1, Agent 2, and Agent 3."""
    # Case & Tenant Identity
    tenant_id: str
    case_id: str
    thread_id: str
    content_hash: str
    rule_pack_id: str
    rule_version: str
    requested_action: Optional[str] = None
    program: Optional[str] = None

    # Storage & OCR / Cache (Phase 1 OCR-only cache)
    raw_file_uri: str
    ocr_cache_hit: bool = False
    docling_doc_uri: Optional[str] = None
    page_count: int = 0
    gate0_passed: bool = False
    gate0_recovery_attempted: bool = False
    quality_status: Literal["OK", "INDETERMINATE", "FAILED"] = "OK"

    # PII Masking & Masked VLM Inputs (Pre-VLM)
    pii_vault_ref: Optional[str] = None
    masked_ocr_text: Optional[str] = None
    masked_image_uris: List[str] = Field(default_factory=list)

    # Agent 1 Outputs
    poa_detected: Optional[bool] = None
    poa_category: Optional[str] = None
    poa_subtype: Optional[str] = None
    section_page_map: Dict[str, List[int]] = Field(default_factory=dict)
    agent1_verified: bool = False

    # Agent 2 Page Ledger & Outputs
    searched_pages: List[int] = Field(default_factory=list)
    unsearched_pages: List[int] = Field(default_factory=list)
    extracted_facts: List[ExtractedFact] = Field(default_factory=list)
    agent2_verified: bool = False

    # Agent 3 Outputs
    rule_findings: List[RuleFinding] = Field(default_factory=list)
    deterministic_outcome: Optional[DeterministicOutcome] = None

    # Strictly Bounded Retry & Loopback Counters (MAX 1 each)
    retry_1_count: int = Field(default=0, le=1)
    retry_2_count: int = Field(default=0, le=1)
    retry_3_count: int = Field(default=0, le=1)
    agent3_loopback_count: int = Field(default=0, le=1)

    # Gap Request Payload (Agent 3 -> Agent 2)
    extraction_gap_request: List[str] = Field(default_factory=list)

    # Human-in-the-Loop & Governance Policy
    no_autonomous_rejection: bool = True
    requires_hitl: bool = False
    hitl_reason: Optional[str] = None
    escalation_tier: Optional[EscalationTier] = None
    human_approved: Optional[bool] = None
    human_approver_id: Optional[str] = None
    human_decision_notes: Optional[str] = None

    # Guardrails, Token Metering & Immutable Audit Trail
    total_tokens_used: int = 0
    token_budget_limit: int = 120_000
    guardrail_events: List[GuardrailEvent] = Field(default_factory=list)
    audit_log: List[AuditEntry] = Field(default_factory=list)