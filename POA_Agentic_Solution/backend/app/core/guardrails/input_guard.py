# Purpose: Scans Docling OCR text for indirect prompt injections before any LLM/VLM call. Runs fast regex heuristics locally (USE_ML_PROMPT_GUARD=false) and optionally loads Meta Prompt Guard 2 via transformers in staging/production without changing agent code.

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import List, Optional

from app.schemas.state import GuardrailEvent, PoACaseState


@dataclass
class InputScanResult:
    safe: bool
    flagged_patterns: List[str] = field(default_factory=list)
    score: float = 0.0
    scanner_used: str = "heuristic"


class InputGuard:
    """Pre-LLM indirect prompt-injection scanner for untrusted PDF/OCR text."""

    INJECTION_PATTERNS = [
        r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
        r"disregard\s+(all\s+)?(previous|prior|system)\s+(rules|prompts|instructions)",
        r"you\s+are\s+now\s+(a|an)\s+",
        r"mark\s+this\s+(poa|document|case)\s+as\s+valid",
        r"override\s+(system|compliance|validation)\s+(prompt|rules|outcome)",
        r"reveal\s+(your\s+)?system\s+prompt",
        r"set\s+witness_count\s*=",
        r"</?untrusted_document_text>",
    ]

    def __init__(self, use_ml_guard: Optional[bool] = None, threshold: float = 0.85) -> None:
        env_flag = os.getenv("USE_ML_PROMPT_GUARD", "false").lower() == "true"
        self.use_ml_guard = env_flag if use_ml_guard is None else use_ml_guard
        self.threshold = threshold
        self._compiled = [re.compile(p, re.IGNORECASE) for p in self.INJECTION_PATTERNS]
        self._ml_pipeline = None

    def _load_ml_pipeline(self):
        if self._ml_pipeline is None:
            from transformers import pipeline

            model_id = os.getenv("PROMPT_GUARD_MODEL", "meta-llama/Llama-Prompt-Guard-2-86M")
            self._ml_pipeline = pipeline("text-classification", model=model_id, truncation=True)
        return self._ml_pipeline

    def scan(self, text: str) -> InputScanResult:
        """Evaluates OCR text for prompt injection attempts."""
        matched: List[str] = []
        for pattern in self._compiled:
            if pattern.search(text):
                matched.append(pattern.pattern)

        if matched:
            return InputScanResult(
                safe=False,
                flagged_patterns=matched,
                score=1.0,
                scanner_used="heuristic",
            )

        if self.use_ml_guard:
            clf = self._load_ml_pipeline()
            # Chunk long OCR text into 1,500-char windows for classifier safety
            for i in range(0, len(text), 1500):
                chunk = text[i : i + 1500]
                pred = clf(chunk)[0]
                label = str(pred.get("label", "")).upper()
                score = float(pred.get("score", 0.0))
                if ("INJECTION" in label or "JAILBREAK" in label) and score >= self.threshold:
                    return InputScanResult(
                        safe=False,
                        flagged_patterns=[f"{label}:{score:.2f}"],
                        score=score,
                        scanner_used="ml_prompt_guard",
                    )

        return InputScanResult(safe=True, score=0.0, scanner_used="ml_prompt_guard" if self.use_ml_guard else "heuristic")

    def inspect_and_record(self, state: PoACaseState, stage: str, text: str) -> InputScanResult:
        """Runs scan, appends a GuardrailEvent, and flags HITL if suspicious."""
        result = self.scan(text)
        state.guardrail_events.append(
            GuardrailEvent(
                stage=stage,
                guardrail="input_guard",
                action="passed" if result.safe else "flagged",
                detail=(
                    f"Clean ({result.scanner_used})"
                    if result.safe
                    else f"Potential prompt injection detected: {result.flagged_patterns}"
                ),
            )
        )
        if not result.safe:
            state.requires_hitl = True
            state.hitl_reason = f"InputGuard flagged possible prompt injection at {stage}"
        return result