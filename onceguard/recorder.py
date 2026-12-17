"""Recorder: wrap tools / LLM calls, get a sealed trace. Virtual clock + seed."""
from __future__ import annotations

import functools
import random
import time
from typing import Any, Callable

from .models import Event, Trace
from .redact import redact_value


class VirtualClock:
    """Deterministic clock: time only moves when you advance it."""

    def __init__(self, start: float = 1_700_000_000.0) -> None:
        self._now = start

    def now(self) -> float:
        return self._now

    def advance(self, seconds: float) -> float:
        if seconds < 0:
            raise ValueError("clock cannot go backwards")
        self._now += seconds
        return self._now


class Recorder:
    def __init__(self, agent: str, task: str = "", seed: int = 0,
                 virtual_clock: bool = False, redact: bool = True,
                 metadata: dict[str, Any] | None = None) -> None:
        self.trace = Trace(agent=agent, task=task, seed=seed,
                           metadata=metadata or {})
        self.rng = random.Random(seed)
        self.clock = VirtualClock() if virtual_clock else None
        self.redact = redact
        self._started = False

    def _ts(self) -> float:
        return self.clock.now() if self.clock else time.time()

    def _clean(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.redact:
            return payload
        cleaned, hits = redact_value(payload)
        if hits:
            cleaned["_redacted"] = sorted(set(hits))
        return cleaned

    def emit(self, kind: str, name: str = "", payload: dict[str, Any] | None = None,
             **kw: Any) -> Event:
        return self.trace.append(Event(kind=kind, name=name, ts=self._ts(),
                                       payload=self._clean(payload or {}), **kw))

    def __enter__(self) -> "Recorder":
        self._started = True
        self.emit("run_start", self.trace.agent,
                  {"task": self.trace.task, "seed": self.trace.seed})
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc is not None:
            self.emit("run_end", self.trace.agent,
                      {"output": None, "error": f"{exc_type.__name__}: {exc}"})
        return False

    def finish(self, output: Any) -> Trace:
        self.emit("run_end", self.trace.agent, {"output": output})
        return self.trace

    # -- wrappers --------------------------------------------------------
    def tool(self, name: str | None = None) -> Callable:
        def deco(fn: Callable) -> Callable:
            tool_name = name or fn.__name__

            @functools.wraps(fn)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                self.emit("tool_call", tool_name,
                          {"args": list(args), "kwargs": kwargs})
                t0 = time.perf_counter()
                try:
                    result = fn(*args, **kwargs)
                except Exception as exc:  # record, then re-raise: never swallow
                    self.emit("tool_error", tool_name,
                              {"error": f"{type(exc).__name__}: {exc}"},
                              duration_ms=round((time.perf_counter() - t0) * 1000, 3))
                    raise
                self.emit("tool_result", tool_name, {"result": result},
                          duration_ms=round((time.perf_counter() - t0) * 1000, 3))
                return result
            return wrapper
        return deco

    def llm_call(self, model: str, prompt: str, response: str,
                 tokens_in: int = 0, tokens_out: int = 0,
                 cost_usd: float = 0.0) -> None:
        self.emit("llm_request", model, {"prompt": prompt})
        self.emit("llm_response", model, {"response": response},
                  tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost_usd)

    def retrieval(self, query: str, docs: list[Any]) -> None:
        self.emit("retrieval", "search", {"query": query, "docs": docs})

    def decision(self, what: str, why: str = "") -> None:
        self.emit("decision", what, {"why": why})
