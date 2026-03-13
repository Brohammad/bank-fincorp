from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict


@dataclass
class CheckpointStore:
    """Tiny JSON checkpoint store keyed by conversation_id.

    This is intentionally simple and deterministic for the case study.
    It stores the last known conversation state needed to resume content
    across turns.
    """

    root: Path

    def _path(self, conversation_id: str) -> Path:
        safe = "".join(ch for ch in conversation_id if ch.isalnum() or ch in ("-", "_"))
        return self.root / "checkpoints" / f"{safe}.json"

    def load(self, conversation_id: str) -> Dict[str, Any] | None:
        p = self._path(conversation_id)
        if not p.exists():
            return None
        return json.loads(p.read_text(encoding="utf-8"))

    def save(self, conversation_id: str, state: Dict[str, Any]) -> None:
        p = self._path(conversation_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(state, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
