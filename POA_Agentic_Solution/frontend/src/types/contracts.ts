// Purpose: Single source of truth for frontend TypeScript types, strictly mirrored with backend/app/schemas/rule_pack.py and backend/app/schemas/state.py.

export type LegalDomain = "A" | "B" | "C" | "D" | "E" | "F" | "G" | "R";
export type FieldGroup = "A" | "B" | "C" | "D";
export type PoACategory = "healthcare" | "financial" | "combined" | "other";
export type RuleType = "deterministic" | "llm_clause";
export type RuleSeverity = "critical" | "warning" | "info";
export type IntakeGate =
  | "gate1_lookalike"
  | "gate2_necessary"
  | "gate3_supporting";

export type FindingStatus =
  | "PASS"
  | "FAIL"
  | "WARNING"
  | "NA"
  | "INSUFFICIENT_EVIDENCE";

export type DeterministicOutcome =
  | "VALID"
  | "VALID_WITH_CONDITIONS"
  | "PENDING"
  | "INVALID";

export type EscalationTier = "paralegal" | "attorney";

export interface IntakeSignal {
  signal_id: string;
  gate: IntakeGate;
  name: string;
  description: string;
  keywords: string[];
  required: boolean;
}

export interface RequiredFieldDef {
  field_key: string;
  label: string;
  group: FieldGroup;
  data_type: "string" | "date" | "boolean" | "list" | "enum";
  required: boolean;
  is_critical: boolean;
  is_pii: boolean;
  allowed_values?: string[] | null;
  extraction_hint?: string;
  requires_bbox_citation: boolean;
}

export interface ValidationRuleDef {
  rule_id: string;
  domain: LegalDomain;
  rule_type: RuleType;
  severity: RuleSeverity;
  title: string;
  description: string;
  statutory_citation: string;
  applies_to: PoACategory[];
  required_fact_keys: string[];
  expression?: string | null;
  llm_prompt_guidance?: string | null;
}

export interface JurisdictionRulePack {
  pack_id: string;
  version: string;
  country: string;
  jurisdiction: string;
  status: "draft" | "approved" | "deprecated";
  effective_from: string;
  approved_by?: string | null;
  approved_at?: string | null;
  intake_signals: IntakeSignal[];
  required_fields: RequiredFieldDef[];
  validation_rules: ValidationRuleDef[];
  metadata?: Record<string, string>;
}

export interface BoundingBoxCitation {
  page_no: number;
  bbox: [number, number, number, number]; // [x0, y0, x1, y1]
  verbatim_quote: string;
  crop_uri?: string | null;
}

export interface ExtractedFact {
  field_key: string;
  value: unknown;
  group: string;
  confidence: number;
  citations: BoundingBoxCitation[];
  missing_reason?: string | null;
  is_verified: boolean;
}

export interface RuleFinding {
  rule_id: string;
  domain: string;
  status: FindingStatus;
  rationale: string;
  statutory_citation: string;
  citations: BoundingBoxCitation[];
  is_deterministic: boolean;
  is_verified: boolean;
}