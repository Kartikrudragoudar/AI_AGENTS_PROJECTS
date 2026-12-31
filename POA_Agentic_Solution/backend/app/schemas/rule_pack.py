from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class LegalDomain(str, Enum):
    """8 statutory validation domains evaluated by Agent 3."""
    INTEGRITY = "A"       # Document integrity, completeness, alterations
    PRINCIPAL = "B"       # Principal identity, capacity, signature
    AGENT = "C"           # Attorney-in-fact identity, eligibility, successors
    EXECUTION = "D"       # Witnesses, notarisation, stamp duty, registration
    EFFECTIVENESS = "E"   # Dates, activation, springing trigger, durability, revocation
    AUTHORITY = "F"       # Scope of powers, restrictions, healthcare vs. financial
    PROGRAM = "G"         # Program / payer / lender / hospital-specific rules
    FEDERAL = "R"         # Federal / national overriding statutes


class FieldGroup(str, Enum):
    """4 parallel extraction groups executed by Agent 2."""
    PARTIES = "A"         # Principal, agents, successors, metadata
    AUTHORITY = "B"       # Powers, restrictions, healthcare vs. financial
    EFFECTIVENESS = "C"   # Dates, activation, durability, revocation
    EXECUTION = "D"       # Signatures, witnesses, notary, supporting docs


class PoACategory(str, Enum):
    HEALTHCARE = "healthcare"
    FINANCIAL = "financial"
    COMBINED = "combined"
    OTHER = "other"


class RuleType(str, Enum):
    DETERMINISTIC = "deterministic"  # Evaluated via simpleeval (no LLM)
    LLM_CLAUSE = "llm_clause"        # Evaluated by Agent 3 with strict citation grounding


class RuleSeverity(str, Enum):
    CRITICAL = "critical"  # Failure blocks VALID outcome -> escalates to HITL
    WARNING = "warning"    # Produces VALID_WITH_CONDITIONS
    INFO = "info"


class IntakeSignal(BaseModel):
    """Lookalike filters, N1–N4 necessary gates, and C1–C11 supporting signals for Agent 1."""
    signal_id: str = Field(..., examples=["N1", "C3", "LK1"])
    gate: Literal["gate1_lookalike", "gate2_necessary", "gate3_supporting"]
    name: str
    description: str
    keywords: List[str] = Field(default_factory=list)
    required: bool = False


class RequiredFieldDef(BaseModel):
    """Field extraction contract for Agent 2 (Group A–D)."""
    field_key: str = Field(..., examples=["principal_full_name", "execution_date"])
    label: str
    group: FieldGroup
    data_type: Literal["string", "date", "boolean", "list", "enum"]
    required: bool = True
    is_critical: bool = False
    is_pii: bool = False
    allowed_values: Optional[List[str]] = None
    extraction_hint: str = ""
    requires_bbox_citation: bool = True


class ValidationRuleDef(BaseModel):
    """Individual rule inside Agent 3's Approved Rule Repository."""
    rule_id: str = Field(..., examples=["IN-KA-D-001", "US-CA-E-004"])
    domain: LegalDomain
    rule_type: RuleType
    severity: RuleSeverity = RuleSeverity.CRITICAL
    title: str
    description: str
    statutory_citation: str = Field(..., examples=["Karnataka Stamp Act Sec. 19", "CA Prob. Code § 4121"])
    applies_to: List[PoACategory] = Field(default_factory=lambda: [PoACategory.FINANCIAL, PoACategory.COMBINED])
    required_fact_keys: List[str] = Field(default_factory=list)
    expression: Optional[str] = Field(
        default=None,
        description="Safe simpleeval boolean expression used when rule_type == 'deterministic'",
    )
    llm_prompt_guidance: Optional[str] = Field(
        default=None,
        description="Targeted evaluation guidance used when rule_type == 'llm_clause'",
    )


class JurisdictionRulePack(BaseModel):
    """Versioned Rule Pack powering the 3-tab Rule Studio and all 3 agents."""
    pack_id: str = Field(..., examples=["IN-KA", "US-CA"])
    version: str = Field(..., examples=["1.0.0"])
    country: str = Field(..., examples=["IN", "US"])
    jurisdiction: str = Field(..., examples=["Karnataka", "California"])
    status: Literal["draft", "approved", "deprecated"] = "draft"
    effective_from: str = Field(..., examples=["2026-01-01"])
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None

    # Tab 1: Feeds Agent 1
    intake_signals: List[IntakeSignal] = Field(default_factory=list)
    # Tab 2: Feeds Agent 2
    required_fields: List[RequiredFieldDef] = Field(default_factory=list)
    # Tab 3: Feeds Agent 3
    validation_rules: List[ValidationRuleDef] = Field(default_factory=list)

    metadata: Dict[str, str] = Field(default_factory=dict)