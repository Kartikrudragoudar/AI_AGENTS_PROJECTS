# Purpose: Loads seed Rule Packs from rule_packs/ JSON files, stores draft edits, and handles Maker-Checker publishing (draft → approved). Keeps a clean repository interface so you can swap in PostgreSQL/SQLAlchemy later without changing any route code.

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from app.schemas.rule_pack import JurisdictionRulePack


class RulePackRepository:
    """In-memory + JSON-seeded repository for versioned Jurisdiction Rule Packs."""

    def __init__(self, seed_dir: Path | None = None) -> None:
        self._packs: Dict[str, JurisdictionRulePack] = {}
        self.seed_dir = seed_dir or Path(__file__).resolve().parents[3] / "rule_packs"
        self._load_seeds()

    def _load_seeds(self) -> None:
        if not self.seed_dir.exists():
            return
        for path in self.seed_dir.rglob("*.json"):
            if "schemas" in path.parts:
                continue
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                pack = JurisdictionRulePack.model_validate(raw)
                self._packs[pack.pack_id] = pack
            except Exception:
                continue

    def list_all(self) -> List[JurisdictionRulePack]:
        return list(self._packs.values())

    def get(self, pack_id: str) -> Optional[JurisdictionRulePack]:
        return self._packs.get(pack_id)

    def save_draft(self, pack: JurisdictionRulePack) -> JurisdictionRulePack:
        draft = pack.model_copy(update={"status": "draft", "approved_by": None, "approved_at": None})
        self._packs[draft.pack_id] = draft
        return draft

    def publish(self, pack_id: str, approver: str = "legal_admin") -> JurisdictionRulePack:
        pack = self._packs.get(pack_id)
        if not pack:
            raise KeyError(f"Rule pack '{pack_id}' not found.")
        published = pack.model_copy(
            update={
                "status": "approved",
                "approved_by": approver,
                "approved_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._packs[pack_id] = published
        return published


rule_repo = RulePackRepository()