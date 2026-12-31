# Purpose: Strict Pydantic v2 contracts for Agent 2's structured extraction output and targeted gap-fill requests coming back from Agent 3.

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.state import ExtractedFact


class Agent2ExtractionOutput(BaseModel):
    facts: List[ExtractedFact] = Field(default_factory=list)
    pages_searched: List[int] = Field(default_factory=list)
    unresolved_field_keys: List[str] = Field(default_factory=list)
    needs_crop_retry: bool = False
    retry_reason: Optional[str] = None