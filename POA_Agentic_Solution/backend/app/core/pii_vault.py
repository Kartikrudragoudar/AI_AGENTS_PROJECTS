from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore

try:
    from presidio_analyzer import AnalyzerEngine
except ImportError:
    AnalyzerEngine = None  # type: ignore


@dataclass
class PIIVaultEntry:
    """Case-scoped reversible mapping kept strictly inside backend memory/vault."""

    case_id: str
    token_to_value: Dict[str, str] = field(default_factory=dict)
    value_to_token: Dict[str, str] = field(default_factory=dict)

    def register(self, entity_type: str, raw_value: str) -> str:
        if raw_value in self.value_to_token:
            return self.value_to_token[raw_value]
        idx = sum(1 for k in self.token_to_value if k.startswith(f"[{entity_type}_")) + 1
        token = f"[{entity_type}_{idx}]"
        self.token_to_value[token] = raw_value
        self.value_to_token[raw_value] = token
        return token


class PIIVaultService:
    """Pre-VLM text & pixel PII masking + deterministic Step-6 re-hydration."""

    DEFAULT_ENTITIES = [
        "PERSON",
        "PHONE_NUMBER",
        "EMAIL_ADDRESS",
        "US_SSN",
        "CREDIT_CARD",
        "US_DRIVER_LICENSE",
    ]

    FALLBACK_PATTERNS = {
        "EMAIL_ADDRESS": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "PHONE_NUMBER": re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}\b"),
        "US_SSN": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    }

    def __init__(self) -> None:
        self.analyzer = AnalyzerEngine() if AnalyzerEngine is not None else None
        self._store: Dict[str, PIIVaultEntry] = {}

    def _get_vault(self, case_id: str) -> PIIVaultEntry:
        if case_id not in self._store:
            self._store[case_id] = PIIVaultEntry(case_id=case_id)
        return self._store[case_id]

    def mask_text(self, case_id: str, text: str, language: str = "en") -> Tuple[str, int]:
        """Replaces sensitive entities with deterministic role tokens (e.g., [PERSON_1])."""
        vault = self._get_vault(case_id)
        masked = text
        redactions = 0

        if self.analyzer is not None:
            results = self.analyzer.analyze(
                text=text, entities=self.DEFAULT_ENTITIES, language=language
            )
            results = sorted(results, key=lambda r: r.start, reverse=True)
            for res in results:
                raw_val = masked[res.start : res.end]
                if not raw_val.strip():
                    continue
                token = vault.register(res.entity_type, raw_val)
                masked = masked[: res.start] + token + masked[res.end :]
                redactions += 1
            return masked, redactions

        # Lightweight regex fallback when Presidio is unavailable
        for entity_type, pattern in self.FALLBACK_PATTERNS.items():
            for match in reversed(list(pattern.finditer(masked))):
                raw_val = match.group(0)
                token = vault.register(entity_type, raw_val)
                masked = masked[: match.start()] + token + masked[match.end() :]
                redactions += 1
        return masked, redactions

    def mask_image_regions(
        self,
        page_image_path: Path,
        pii_bboxes: List[List[float]],
        output_path: Path,
    ) -> Path:
        """Blacks out PII bounding boxes on page images before sending to any VLM."""
        if cv2 is None:
            raise RuntimeError("opencv-python is required for image pixel masking.")
        img = cv2.imread(str(page_image_path))
        if img is None:
            raise FileNotFoundError(f"Could not read page image for pixel masking: {page_image_path}")
        for bbox in pii_bboxes:
            x0, y0, x1, y1 = [int(round(v)) for v in bbox]
            cv2.rectangle(img, (x0, y0), (x1, y1), (0, 0, 0), thickness=-1)
        cv2.imwrite(str(output_path), img)
        return output_path

    def rehydrate_text(
        self, case_id: str, text: str, allowed_tokens: List[str] | None = None
    ) -> str:
        """Restores authorized identifiers at Agent 2 Step 6."""
        vault = self._store.get(case_id)
        if not vault:
            return text
        restored = text
        for token, raw_val in vault.token_to_value.items():
            if allowed_tokens is not None and token not in allowed_tokens:
                continue
            restored = restored.replace(token, raw_val)
        return restored