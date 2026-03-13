from __future__ import annotations

import time
from typing import Any, Dict


class LatencyTracker:
    """Collect per-node and end-to-end latency metrics.

    Stored in-memory inside a single chat request. For persistence, the
    ChatService writes these into the audit record.
    """

    def __init__(self) -> None:
        self._t0 = time.perf_counter()
        self._node_starts: dict[str, float] = {}
        self.node_ms: dict[str, float] = {}

    def start_node(self, node: str) -> None:
        self._node_starts[node] = time.perf_counter()

    def finish_node(self, node: str) -> None:
        t0 = self._node_starts.pop(node, None)
        if t0 is None:
            return
        self.node_ms[node] = (time.perf_counter() - t0) * 1000.0

    def total_ms(self) -> float:
        return (time.perf_counter() - self._t0) * 1000.0

    def snapshot(self) -> Dict[str, Any]:
        return {"total_ms": self.total_ms(), "node_ms": dict(self.node_ms)}
