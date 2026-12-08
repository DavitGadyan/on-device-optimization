"""Actions that change something go through a proposal and an explicit confirmation. The model only proposes."""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path

from pydantic import BaseModel, Field

PENDING_TTL_S = 300


class WorkOrder(BaseModel):
    asset: str = Field(description="Equipment name, for example 'CV-200 conveyor'")
    problem: str = Field(description="What is wrong, in one sentence")
    action: str = Field(description="What the technician should do")
    priority: str = Field(pattern="^(low|medium|high)$")
    parts: list[str] = Field(default_factory=list, description="Part numbers named in the note, if any")


class ActionStore:
    def __init__(self, path: Path) -> None:
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS work_orders (id TEXT PRIMARY KEY, created REAL, confirmed REAL, body TEXT)")
        self.pending: dict[str, tuple[float, WorkOrder]] = {}

    def propose(self, order: WorkOrder) -> str:
        pid = uuid.uuid4().hex[:12]
        self.pending[pid] = (time.time(), order)
        return pid

    def confirm(self, pid: str) -> dict:
        item = self.pending.pop(pid, None)
        if item is None:
            raise KeyError("no such proposal, or it was already confirmed")
        created, order = item
        if time.time() - created > PENDING_TTL_S:
            raise TimeoutError("proposal expired; ask again")
        wid = f"WO-{int(time.time())}-{pid[:4]}"
        self.db.execute("INSERT INTO work_orders VALUES (?,?,?,?)", (wid, created, time.time(), order.model_dump_json()))
        self.db.commit()
        return {"id": wid, **order.model_dump()}

    def cancel(self, pid: str) -> bool:
        return self.pending.pop(pid, None) is not None

    def list(self, limit: int = 20) -> list[dict]:
        rows = self.db.execute("SELECT id, created, confirmed, body FROM work_orders ORDER BY confirmed DESC LIMIT ?", (limit,))
        return [{"id": r[0], "created": r[1], "confirmed": r[2], **json.loads(r[3])} for r in rows]
