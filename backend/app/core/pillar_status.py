"""Tracks live status for the 5 pillar-status cards in the dashboard
(vision, nlp, forecasting, data_infra, agent). Each background runner updates
its own entry; the data_infra entry reflects the event bus heartbeat.
"""

from __future__ import annotations

import time
from typing import Literal

from pydantic import BaseModel

PillarName = Literal["vision", "nlp", "forecasting", "data_infra", "agent"]
PillarState = Literal["online", "processing", "offline"]


class PillarStatus(BaseModel):
    name: PillarName
    state: PillarState
    detail: str = ""
    updated_at: float = 0.0


class PillarStatusTracker:
    def __init__(self) -> None:
        self._statuses: dict[PillarName, PillarStatus] = {
            name: PillarStatus(name=name, state="offline", updated_at=time.time())
            for name in ("vision", "nlp", "forecasting", "data_infra", "agent")
        }

    def set(self, name: PillarName, state: PillarState, detail: str = "") -> None:
        self._statuses[name] = PillarStatus(
            name=name, state=state, detail=detail, updated_at=time.time()
        )

    def all(self) -> list[PillarStatus]:
        return list(self._statuses.values())


pillar_status_tracker = PillarStatusTracker()
