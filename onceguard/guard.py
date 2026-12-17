"""Runtime guard: reconcile-before-retry, never blind-retry a write."""
from __future__ import annotations

import functools
import threading
from dataclasses import dataclass
from typing import Any, Callable

from .ledger import IntentLedger, IntentState, intent_key


class AmbiguousOutcome(Exception):
    """The tool may or may not have committed (timeout, crash, 5xx)."""


class DefiniteFailure(Exception):
    """The tool definitely did not commit (validation, 4xx). Safe to retry."""


class DuplicateBlocked(Exception):
    def __init__(self, key: str, cached_result: Any = None) -> None:
        super().__init__(f"duplicate intent blocked: {key}")
        self.key = key
        self.cached_result = cached_result


class UnknownOutcome(Exception):
    def __init__(self, key: str, cause: BaseException | None = None) -> None:
        super().__init__(f"outcome unknown for intent {key}; reconcile before retry")
        self.key = key
        self.cause = cause


@dataclass
class GuardResult:
    result: Any
    key: str
    state: IntentState
    attempts: int
    deduplicated: bool = False
    reconciled: bool = False


# Probe: given intent, return the committed result/effect if it exists,
# None if provably absent, or raise AmbiguousOutcome if it cannot tell.
Probe = Callable[[Any], Any]


class OnceGuard:
    """Drop-in guard around any write tool.

    Guarantee, stated precisely:
    - With a tool that honours idempotency keys OR a read-back probe:
      at-most-once committed effect per intent, across retries/restarts
      (ledger on disk).
    - With neither: duplicates are *detected and blocked after the first
      known commit*, and ambiguous outcomes are surfaced as UNKNOWN instead
      of being blindly retried. True exactly-once is impossible there;
      anyone claiming otherwise is selling something.
    """

    def __init__(self, ledger: IntentLedger | None = None,
                 scope: str = "default", max_attempts: int = 3,
                 on_duplicate: str = "return_cached") -> None:
        if on_duplicate not in ("return_cached", "raise"):
            raise ValueError("on_duplicate must be return_cached|raise")
        self.ledger = ledger or IntentLedger()
        self.scope = scope
        self.max_attempts = max_attempts
        self.on_duplicate = on_duplicate
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def _lock_for(self, key: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(key, threading.Lock())

    def execute(self, tool: str, intent: Any, fn: Callable[..., Any],
                probe: Probe | None = None,
                supports_idempotency_key: bool = False) -> GuardResult:
        key = intent_key(tool, intent, self.scope)
        with self._lock_for(key):  # serialise same-intent callers in-process
            return self._execute_locked(tool, intent, fn, probe,
                                        supports_idempotency_key, key)

    def _execute_locked(self, tool, intent, fn, probe, supports_key, key):
        rec = self.ledger.begin(tool, intent, self.scope)
        if rec.state.is_committed:
            if self.on_duplicate == "raise":
                raise DuplicateBlocked(key, rec.result)
            return GuardResult(rec.result, key, rec.state, rec.attempts,
                               deduplicated=True)
        if rec.state is IntentState.UNKNOWN:
            resolved = self._reconcile(key, intent, probe)
            if resolved is not None:
                return resolved
            rec = self.ledger.get(key)  # type: ignore[assignment]

        last_error: BaseException | None = None
        while rec.attempts < self.max_attempts:
            try:
                result = fn(idempotency_key=key) if supports_key else fn()
            except DefiniteFailure as exc:
                last_error = exc
                rec = self.ledger.transition(
                    key, IntentState.FAILED, error=str(exc),
                    note="definite failure", count_attempt=True)
                continue
            except (AmbiguousOutcome, TimeoutError, ConnectionError) as exc:
                last_error = exc
                rec = self.ledger.transition(
                    key, IntentState.UNKNOWN, error=str(exc),
                    note="ambiguous outcome", count_attempt=True)
                resolved = self._reconcile(key, intent, probe)
                if resolved is not None:
                    return resolved
                # Probe proved absence: retry is now safe, loop again.
                rec = self.ledger.get(key)  # type: ignore[assignment]
                continue
            rec = self.ledger.transition(
                key, IntentState.COMMITTED, result=result,
                note="tool success", count_attempt=True)
            return GuardResult(result, key, rec.state, rec.attempts)
        raise DefiniteFailure(
            f"intent {key} failed after {rec.attempts} attempts: {last_error}")

    def _reconcile(self, key: str, intent: Any,
                   probe: Probe | None) -> GuardResult | None:
        """Return a result if probe resolves UNKNOWN, else None.

        None means: probe proved absence (retry may proceed) — caller
        re-reads state. Raises UnknownOutcome if nobody can tell.
        """
        if probe is None:
            raise UnknownOutcome(key)
        try:
            found = probe(intent)
        except AmbiguousOutcome as exc:
            raise UnknownOutcome(key, exc) from exc
        if found is not None:
            rec = self.ledger.transition(
                key, IntentState.RECONCILED_COMMITTED, result=found,
                note="probe found committed effect")
            return GuardResult(found, key, rec.state, rec.attempts,
                               deduplicated=True, reconciled=True)
        self.ledger.transition(key, IntentState.RECONCILED_ABSENT,
                               note="probe proved absence; retry allowed")
        return None

    def wrap(self, tool: str, intent_of: Callable[..., Any],
             probe: Probe | None = None,
             supports_idempotency_key: bool = False) -> Callable:
        """Decorator: @guard.wrap('charge', intent_of=lambda amt, to: {...})"""
        def deco(fn: Callable) -> Callable:
            @functools.wraps(fn)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                intent = intent_of(*args, **kwargs)
                if supports_idempotency_key:
                    call = lambda idempotency_key: fn(  # noqa: E731
                        *args, idempotency_key=idempotency_key, **kwargs)
                else:
                    call = lambda: fn(*args, **kwargs)  # noqa: E731
                return self.execute(tool, intent, call, probe=probe,
                                    supports_idempotency_key=supports_idempotency_key).result
            return wrapper
        return deco
