from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from app.models.schemas import AuditRecord


class AuditStore:
    """File-based audit store (MVP).

    Stores audit JSON files under `<backend>/data/audit/`.
    """

    def __init__(self, base_dir: Path):
        self._dir = base_dir / "audit"
        self._dir.mkdir(parents=True, exist_ok=True)

    def new_id(self) -> str:
        return uuid.uuid4().hex

    def save(self, record: AuditRecord) -> None:
        path = self._dir / f"{record.audit_id}.json"
        path.write_text(record.model_dump_json(indent=2), encoding="utf-8")

    def load(self, audit_id: str) -> Optional[AuditRecord]:
        path = self._dir / f"{audit_id}.json"
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return AuditRecord.model_validate(data)
