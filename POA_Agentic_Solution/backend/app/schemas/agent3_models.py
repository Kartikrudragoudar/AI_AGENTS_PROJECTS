# Purpose: Strict Pydantic v2 output contract for Agent 3's LLM clause evaluations.

from __future__ import annotations

from typing import List
from pydantic import BaseModel, Field

from app.schemas.state import RuleFinding


class Agent3ClauseOutput(BaseModel):
    findings: List[RuleFinding] = Field(default_factory=list)
    missing_fact_keys: List[str] = Field(default_factory=list)