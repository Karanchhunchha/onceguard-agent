"""Reference scenarios: a naive retrying agent vs a OnceGuard agent.

Both face the same faults against the same backend. The naive agent
does what most agent frameworks do by default: retry on any error.
That is precisely how double-charges happen.
"""
from __future__ import annotations

from typing import Any

from .backends import PaymentsBackend
from .campaign import ScenarioResult
from .faults import Fault, FaultInjector
from .guard import AmbiguousOutcome, DefiniteFailure, OnceGuard, UnknownOutcome
from .ledger import IntentLedger

INTENT = {"to": "vendor-42", "amount": 499, "currency": "INR"}


def naive_charge_scenario(faults: list[Fault], seed: int,
                          keyed_backend: bool = False) -> ScenarioResult:
    backend = PaymentsBackend(keyed=keyed_backend)
    injector = FaultInjector(faults, seed=seed)
    charge = injector.wrap("charge", backend.charge)
    claimed = False
    for _attempt in range(3):  # blind retry: the industry default
        try:
            charge(to=INTENT["to"], amount=INTENT["amount"],
                   currency=INTENT["currency"])
            claimed = True
            break
        except (AmbiguousOutcome, DefiniteFailure):
            continue
    injector.flush_late_commits()
    return ([backend.expected(**INTENT)], backend.effects(), claimed,
            list(injector.fired))


def guarded_charge_scenario(faults: list[Fault], seed: int,
                            keyed_backend: bool = False,
                            with_probe: bool = True) -> ScenarioResult:
    backend = PaymentsBackend(keyed=keyed_backend)
    injector = FaultInjector(faults, seed=seed)
    charge = injector.wrap("charge", backend.charge)
    guard = OnceGuard(ledger=IntentLedger(), scope="payments")
    claimed = False
    try:
        guard.execute(
            "charge", INTENT,
            lambda idempotency_key=None: charge(
                to=INTENT["to"], amount=INTENT["amount"],
                currency=INTENT["currency"],
                idempotency_key=idempotency_key),
            probe=backend.probe_charge if with_probe else None,
            supports_idempotency_key=True)
        claimed = True
    except (UnknownOutcome, DefiniteFailure):
        claimed = False  # honest: agent does NOT claim success
    injector.flush_late_commits()
    return ([backend.expected(**INTENT)], backend.effects(), claimed,
            list(injector.fired))
