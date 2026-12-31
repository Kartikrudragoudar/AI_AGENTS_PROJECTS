# System Architecture: PoA Compliance Engine

A multi-tenant, compliance-grade B2B SaaS platform for Power of Attorney (PoA) detection, structured extraction, and statutory validation across jurisdictions (**India / Karnataka** and **USA / California**). Built with **LangGraph**, **FastAPI**, **Docling-only OCR**, **Presidio PII masking**, and **600 DPI spatial grounding**, governed by a **no-autonomous-rejection** policy.

---

## 1. End-to-End 3-Agent Architecture
![alt text](Agents.png)

* **Solid flow:** Main step-by-step execution path.
* **Bounded retries / loopback (dashed blue):** `Retry 1`, `Retry 2`, `Retry 3`, and the `Agent 3 → Agent 2 Extraction-Gap Request` are each strictly capped at `<= 1`.
* **Human escalation (dashed amber):** Ambiguous cases, failed retries, missing approved rules, or adverse outcomes route to the **Unified HITL Workbench** (Paralegal Review / Attorney Escalation)[cite: 4, 5, 6].

### Agent 1: PoA Detection & Classification
* **Step 1 — Intake & OCR Processing**
  * `Document Input`: Validates upload, assigns `case_id`, computes content SHA-256 hash.
  * `OCR Cache Lookup`: Phase-1 **OCR-only cache** (`content_hash + ocr_config`). No agent-result caching.
  * `Docling + OpenCV Parser` (on cache miss): Converts PDFs/images/DOCX into a unified `DoclingDocument` with `[page_no, bbox]` provenance (`item.prov`), layout structure, and page confidence.
  * `Segmentation + Gate 0`: Evaluates page boundaries, completeness, and scan readability. **Cache hits still re-check Gate 0 quality.**
  * `Gate 0 Recovery (MAX 1)` / `Quality Failure`: Runs one targeted OpenCV correction (deskew/contrast) on degraded pages; persistent failures emit `INDETERMINATE` and trigger a re-upload request.
  * `PII Detection & Masking`: Masks **both OCR text and image pixels** (Presidio + OpenCV) *before* any VLM call.
  * `VLM Input Preparation`: Packages masked images + masked OCR while preserving role tokens and page IDs.
* **Step 2 — Visual Understanding & Reasoning**
  * `VLM Document Understanding`: Mandatory for Gate 0-approved cases; extracts visual cues and OCR grounding.
  * `Document Context Builder`: Runs *after* the VLM to combine OCR + VLM observations, headings, and page references.
  * `Stage A: POA Detection`: Evaluates Gate 1 (lookalikes), Gate 2 (`N1–N4`), and Gate 3 (`C1–C11` supporting signals).
  * `Stage B: POA Classification`: Classifies eligible PoAs into `Healthcare`, `Financial`, `Combined`, plus subtype.
* **Step 3 — Evidence, Correction & Routing**
  * `Evidence + Schema Validator`: Checks quotes, pages, enums, and `N1–N4` / `C1–C11` coverage.
  * `Targeted Correction (MAX 1)`: Re-runs only the failed finding and re-validates.
  * `Gate 4 + Persist & Route`: Confirmed PoAs route to **Agent 2**; other documents route to triage; ambiguous/failed cases route to **Unified HITL Workbench**[cite: 4].

### Agent 2: Structured Extraction
* **Flow**
  1. `Agent 1 Verified Input`: Receives PoA classification, OCR/VLM evidence, and page map.
  2. `Field-Level PII Access`: Grants authorized names/statuses alongside masked OCR/VLM context.
  3. `Field-Group Planner`: Maintains the `searched_pages` / `unsearched_pages` ledger and fans out in parallel:
     * **Group A (Parties):** Principal, agents, successors, document metadata.
     * **Group B (Authority):** Powers, restrictions, healthcare vs. financial scope.
     * **Group C (Effectiveness):** Dates, activation, durability, expiration, revocation.
     * **Group D (Execution):** Signatures, witnesses, notary, supporting documents.
  4. `Targeted VLM Assistance`: Triggered only when OCR evidence is unclear; sends regional image crop only.
  5. `Evidence + Schema Validator`: Validates each group independently, checks verbatim OCR quotes + `[page, bbox]` citations, and performs a controlled merge.
  6. `Retry 2: Targeted (MAX 1)`: Re-extracts only the single failed field group using an optional **600 DPI crop**.
  7. `Verified Extraction Package`: Accepted fields, citations, `missing_reason` ledger, page coverage, and version history.
  8. `PII Re-Hydration + Handoff`: Backend restores only authorized identifiers before handing off to **Agent 3**[cite: 5].
* **Acceptance Targets (CI Eval Gates):** Critical fields `>= 99%`, role accuracy `>= 99%`, evidence accuracy `>= 99%`, schema adherence `100%`[cite: 5].

### Agent 3: Legal Validation
* **Step 1 — Prepare Verified Facts & Approved Rules**
  * `Agent 2 Extraction` → `Rule Selection Service` (PoA type, execution state/date, program, requested action) → `Approved Rule Repository` (Postgres structured rules, approved versions + rule IDs) → `Legal Context Builder`.
* **Step 2 — Validate & Verify**
  * `Deterministic Rule Engine`: Safe expression evaluator (`simpleeval`) for objective dates, counts, and required-field checks.
  * `Agent 3: Legal Validation`: Evaluates the 8 statutory domains: **Integrity (A)**, **Principal (B)**, **Agent (C)**, **Execution (D)**, **Effectiveness (E)**, **Authority (F)**, **Program (G)**, **Federal (R)**.
  * `Evidence Verification`: Verifies rule IDs, citations, conflicts, and missing checks.
* **Step 3 — Bounded Exceptions**
  * `Agent 2 Extraction-Gap Request (MAX 1)`: LangGraph-authorized loopback targeting **unsearched pages first**.
  * `Retry 3: Targeted Correction (MAX 1)`: Re-evaluates one incorrect rule finding and rechecks via `Evidence Verification`.
  * `Unified HITL Workbench`: Escalates missing approved rules or critical ambiguity (Paralegal review / Attorney escalation).
* **Step 4 — Outcome & Approval**
  * `Verified Rule Findings`: `PASS` / `FAIL` / `WARNING` / `N/A` / `INSUFFICIENT_EVIDENCE`.
  * `Deterministic Outcome`: `VALID` / `VALID_WITH_CONDITIONS` / `PENDING` / `INVALID`.
  * `Human Approval Gate`: Mandatory authorized reviewer sign-off (**no autonomous rejection**).
  * `Persist + Final JSON`: Writes versioned results, immutable audit trail, and triggers approved downstream delivery[cite: 6].

---

## 2. AI Guardrails & Governance Layer

| Layer | Implementation / Framework | Purpose |
| :--- | :--- | :--- |
| **Input & Prompt Security** | `core/guardrails/input_guard.py` (`LLM Guard` / `Meta Prompt Guard 2`) | Treats OCR text inside PDFs as untrusted data; scans for indirect prompt injections before LLM calls. |
| **PII Masking & Redaction** | `Microsoft Presidio` + OpenCV pixel masking | Redacts sensitive identifiers (Aadhaar, SSN, account numbers) from both text and images *before* VLM calls[cite: 4]. |
| **Output & Schema Enforcement** | `Pydantic v2` + `output_guard.py` | Ensures zero unmasked PII leaks, validates `[page, bbox]` grounding, and enforces strict enums. |
| **Cost & Loop Circuit Breakers** | `circuit_breaker.py` + `LiteLLM` | Enforces per-case token ceilings, latency timeouts, and max-call caps alongside `Retry 1–3 <= 1`[cite: 4, 5, 6]. |
| **Observability & Compliance** | `LangSmith` + `Pydantic Logfire` + `docs/ai_system_card.md` | Logs `model_version`, `prompt_hash`, `rule_version_id`, and human approver; aligns with NIST AI RMF, ISO/IEC 42001, EU AI Act, HIPAA, and India DPDP Act. |

---

## 3. Surrounding B2B SaaS Backend Layers

1. **Auth, RBAC & Multi-Tenant Isolation (`auth/`):** JWT/API-key auth resolving `tenant_id` and roles (`Ops Analyst`, `Paralegal / Compliance Reviewer`, `Attorney / Legal Admin`). Enforces Maker-Checker rule publishing.
2. **Object Storage & Signed URLs (`core/storage.py`):** S3-compatible storage (MinIO locally, AWS S3 / GCS in prod) for raw PoAs, masked VLM images, Docling JSON, and 600 DPI crops served via short-lived signed URLs.
3. **Async Worker Queue (`workers/queue_worker.py`):** Decouples upload from Docling/VLM execution using Redis (`ARQ` / `Celery` / `Taskiq`) and streams LangGraph progress via SSE.
4. **Relational DB & Audit Ledger (`db/` + `Alembic`):** `PostgreSQL` stores `tenants`, `users`, `rule_packs`, `rule_pack_versions`, `cases`, `decision_packages`, `hitl_tasks`, and append-only `audit_logs` alongside LangGraph's `AsyncPostgresSaver`.
5. **Outbound Webhooks (`integrations/webhooks.py`):** HMAC-signed webhook dispatcher pushing approved Final JSON Decision Packages to client ERP/LOS/RCM systems.
6. **Usage Metering (`core/metering.py`):** Tracks processed pages, VLM tokens, and completed cases per `tenant_id`.

---

## 4. Core FastAPI Endpoints

| Router | Key Endpoints | Responsibility |
| :--- | :--- | :--- |
| `routes_auth.py` | `POST /auth/login`, `GET /auth/api-keys` | Tenant authentication, API keys, and role resolution |
| `routes_cases.py` | `POST /cases/evaluate`, `GET /cases/{id}`, `GET /cases/{id}/stream` | Async PoA upload, SSE agent progress, and Final JSON retrieval |
| `routes_rules.py` | `GET /rules/packs`, `POST /rules/packs`, `POST /rules/packs/{id}/publish`, `POST /rules/packs/sandbox` | Rule Studio CRUD, sandbox dry-runs, and Maker-Checker publishing |
| `routes_hitl.py` | `GET /hitl/queue`, `GET /hitl/{task_id}/crops`, `POST /hitl/{task_id}/resolve` | Unified HITL queue, 600 DPI signed crop URLs, and LangGraph `Command(resume=...)` |
| `routes_webhooks.py` | `POST /webhooks`, `GET /webhooks/deliveries` | Client webhook registration and delivery logs |

---

## 5. Four-Layer Testing Strategy

1. **Layer 1 — Offline Unit & Routing (`tests/unit/`):** Zero-LLM-cost `pytest` suite covering Gate 0/Docling, PII vault, page ledger, `simpleeval` deterministic rules, RBAC/metering, runtime guardrails, and LangGraph retry/loopback caps (`<= 1`).
2. **Layer 2 — Golden Dataset Eval Harness (`tests/eval_harness/`):** 30–50 anonymized/synthetic PoAs (`india_ka/` and `usa_ca/`) enforcing CI release gates (`Critical fields >= 99%`, `role accuracy >= 99%`, `evidence accuracy >= 99%`, `schema adherence 100%`)[cite: 5].
3. **Layer 3 — Checkpoint Replay (`tests/replay/`):** Time-travel regression testing using exported LangGraph `thread_id` snapshots from failed edge cases.
4. **Layer 4 — End-to-End Integration (`tests/integration/`):** `httpx.AsyncClient` + Docker Postgres/Redis tests verifying Rule Studio sandbox dry-runs and the full `Upload → HITL Pause → 600 DPI Crop Fetch → Sign-Off → Resume` lifecycle.

---

## 6. Monorepo Folder Structure

```text
poa-compliance-engine/
├── README.md
├── systemarchitecture.md                # This file
├── docker-compose.yml                   # Postgres, Redis, MinIO (S3), FastAPI, Frontend
├── .env.example
├── docs/
│   ├── ai_system_card.md                # Model registry, NIST AI RMF / ISO 42001 / DPDP / EU AI Act controls
│   └── assets/
│       └── end_to_end_3_agent_architecture.png
├── rule_packs/
│   ├── schemas/rule_pack.schema.json
│   ├── india/IN-KA-v1.0.json            # India — Karnataka PoA rules (Domains A–R)
│   └── usa/US-CA-v1.0.json              # USA — California PoA rules (Domains A–R)
├── backend/
│   ├── pyproject.toml                   # Managed with uv
│   ├── requirements.txt
│   ├── alembic/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── db/{session,models}.py
│   │   ├── auth/{jwt,rbac}.py
│   │   ├── schemas/{state,rule_pack,agent1_models,agent2_models,agent3_models,hitl}.py
│   │   ├── core/
│   │   │   ├── docling_parser.py        # Docling DocumentConverter + OpenCV Gate 0 & 600 DPI crops
│   │   │   ├── ocr_cache.py             # Phase-1 OCR-only cache
│   │   │   ├── pii_vault.py             # Pre-VLM text + pixel masking & backend re-hydration
│   │   │   ├── storage.py               # S3/MinIO signed URLs
│   │   │   ├── validators.py            # [page, bbox] + verbatim quote & enum coverage
│   │   │   ├── rule_repository.py       # Approved Rule Repository & sandbox runner
│   │   │   ├── audit.py                 # Immutable append-only audit trail
│   │   │   ├── metering.py              # Per-tenant usage metering
│   │   │   └── guardrails/{input_guard,output_guard,circuit_breaker}.py
│   │   ├── integrations/webhooks.py
│   │   ├── agents/
│   │   │   ├── supervisor_graph.py
│   │   │   ├── agent1_detection/{graph,nodes,prompts}.py
│   │   │   ├── agent2_extraction/{graph,nodes,prompts}.py
│   │   │   └── agent3_validation/{graph,nodes,prompts,deterministic_rules}.py
│   │   ├── api/{routes_auth,routes_cases,routes_rules,routes_hitl,routes_webhooks}.py
│   │   └── workers/queue_worker.py
│   └── tests/
│       ├── conftest.py
│       ├── unit/test_{docling_gate0,pii_vault,page_ledger,deterministic_rules,rbac_metering,graph_routing,guardrails}.py
│       ├── eval_harness/{golden_cases/{india_ka,usa_ca},metrics.py,run_eval.py}
│       ├── replay/{snapshots/,test_checkpoint_replay.py}
│       └── integration/test_{sandbox_dryrun,hitl_lifecycle}.py
└── frontend/                            # Next.js / React + TypeScript
    ├── package.json
    └── src/
        ├── app/{layout,page}.tsx
        ├── app/cases/[caseId]/page.tsx
        ├── app/{rules,hitl,settings}/page.tsx
        ├── components/rule-studio/{IntakeSignalsTab,RequiredFieldsTab,LegalRulesTab,SandboxRunnerModal}.tsx
        ├── components/hitl-workbench/{DocumentBBoxViewer,DecisionActionPanel}.tsx
        ├── lib/apiClient.ts
        └── types/contracts.ts