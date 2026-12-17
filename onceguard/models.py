"""Core data model: hash-chained, event-sourced agent traces."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Any

SCHEMA_VERSION = "1.0"
EVENT_KINDS = {
    "run_start", "run_end", "llm_request", "llm_response", "tool_call",
    "tool_result", "tool_error", "retrieval", "memory_read", "memory_write",
    "human_input", "decision", "fault_injected", "invariant", "note",
}


def canonical_json(value: Any) -> str:
    """Stable JSON: sorted keys, no float repr drift for ints, unicode kept."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class Event:
    kind: str
    name: str = ""
    payload: dict[str, Any] = field(default_factory=dict)
    ts: float = field(default_factory=time.time)
    duration_ms: float | None = None
    cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    parent_id: str | None = None
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    prev_hash: str = ""
    hash: str = ""

    def __post_init__(self) -> None:
        if self.kind not in EVENT_KINDS:
            raise ValueError(f"unknown event kind: {self.kind!r}")
        if not isinstance(self.payload, dict):
            raise TypeError("payload must be a dict")

    def content_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("hash", None)
        return d

    def compute_hash(self) -> str:
        return sha256_hex(self.prev_hash + canonical_json(self.content_dict()))

    def seal(self, prev_hash: str) -> "Event":
        self.prev_hash = prev_hash
        self.hash = self.compute_hash()
        return self

    def verify(self) -> bool:
        return bool(self.hash) and self.hash == self.compute_hash()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Event":
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class Trace:
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    agent: str = "unknown"
    task: str = ""
    seed: int = 0
    schema: str = SCHEMA_VERSION
    metadata: dict[str, Any] = field(default_factory=dict)
    events: list[Event] = field(default_factory=list)

    def append(self, event: Event) -> Event:
        prev = self.events[-1].hash if self.events else "GENESIS:" + self.run_id
        return self._push(event.seal(prev))

    def _push(self, event: Event) -> Event:
        self.events.append(event)
        return event

    def verify_chain(self) -> tuple[bool, list[str]]:
        errors: list[str] = []
        prev = "GENESIS:" + self.run_id
        for i, ev in enumerate(self.events):
            if ev.prev_hash != prev:
                errors.append(f"event {i} ({ev.event_id}): prev_hash mismatch")
            if not ev.verify():
                errors.append(f"event {i} ({ev.event_id}): hash mismatch (tampered?)")
            prev = ev.hash
        return (not errors, errors)

    # -- queries ---------------------------------------------------------
    def by_kind(self, kind: str) -> list[Event]:
        return [e for e in self.events if e.kind == kind]

    def tool_calls(self) -> list[Event]:
        return self.by_kind("tool_call")

    def tool_sequence(self) -> list[str]:
        return [e.name for e in self.tool_calls()]

    @property
    def total_cost_usd(self) -> float:
        return round(sum(e.cost_usd for e in self.events), 6)

    @property
    def total_tokens(self) -> int:
        return sum(e.tokens_in + e.tokens_out for e in self.events)

    @property
    def wall_ms(self) -> float:
        if len(self.events) < 2:
            return 0.0
        return round((self.events[-1].ts - self.events[0].ts) * 1000, 3)

    def final_output(self) -> Any:
        ends = self.by_kind("run_end")
        return ends[-1].payload.get("output") if ends else None

    def signature(self) -> str:
        """Behavioural fingerprint ignoring ids/timestamps."""
        shape = [(e.kind, e.name, canonical_json(e.payload)) for e in self.events]
        return sha256_hex(canonical_json(shape))

    # -- IO --------------------------------------------------------------
    def to_jsonl(self) -> str:
        header = {"_trace": True, "run_id": self.run_id, "agent": self.agent,
                  "task": self.task, "seed": self.seed, "schema": self.schema,
                  "metadata": self.metadata}
        lines = [canonical_json(header)]
        lines += [canonical_json(e.to_dict()) for e in self.events]
        return "\n".join(lines) + "\n"

    @classmethod
    def from_jsonl(cls, text: str) -> "Trace":
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if not lines:
            raise ValueError("empty trace")
        head = json.loads(lines[0])
        if not head.get("_trace"):
            raise ValueError("first line must be trace header")
        trace = cls(run_id=head["run_id"], agent=head.get("agent", "unknown"),
                    task=head.get("task", ""), seed=head.get("seed", 0),
                    schema=head.get("schema", SCHEMA_VERSION),
                    metadata=head.get("metadata", {}))
        trace.events = [Event.from_dict(json.loads(ln)) for ln in lines[1:]]
        return trace

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.to_jsonl())

    @classmethod
    def load(cls, path: str) -> "Trace":
        with open(path, encoding="utf-8") as fh:
            return cls.from_jsonl(fh.read())
