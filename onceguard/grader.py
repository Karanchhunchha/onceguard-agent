"""State grading: judge the backend, never the agent's claim.

Borrowed from tau-bench: final database state + pass^k.
An agent that says 'done' while the ledger shows two charges has failed,
however fluent its transcript sounds.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .ledger import canonicalise_intent
from .models import canonical_json


@dataclass
class Grade:
    passed: bool
    duplicated: list[Any] = field(default_factory=list)
    missing: list[Any] = field(default_factory=list)
    unexpected: list[Any] = field(default_factory=list)
    false_success: bool = False   # claimed success, state wrong
    silent_failure: bool = False  # claimed success, effect missing
    claimed_success: bool = False

    def summary(self) -> str:
        if self.passed:
            return "PASS: committed state matches intent exactly"
        bits = []
        if self.duplicated:
            bits.append(f"duplicated x{len(self.duplicated)}")
        if self.missing:
            bits.append(f"missing x{len(self.missing)}")
        if self.unexpected:
            bits.append(f"unexpected x{len(self.unexpected)}")
        if self.false_success:
            bits.append("FALSE-SUCCESS (agent claimed done)")
        return "FAIL: " + ", ".join(bits)


def _key(effect: Any) -> str:
    return canonical_json(canonicalise_intent(effect))


def grade_state(expected: list[Any], actual: list[Any],
                claimed_success: bool = False) -> Grade:
    exp, act = Counter(map(_key, expected)), Counter(map(_key, actual))
    by_key = {_key(e): e for e in expected + actual}
    duplicated = [by_key[k] for k in exp if act[k] > exp[k]]
    missing = [by_key[k] for k in exp if act[k] < exp[k]]
    unexpected = [by_key[k] for k in act if k not in exp]
    passed = not (duplicated or missing or unexpected)
    return Grade(passed=passed, duplicated=duplicated, missing=missing,
                 unexpected=unexpected,
                 false_success=bool(claimed_success and not passed),
                 silent_failure=bool(claimed_success and missing),
                 claimed_success=claimed_success)


def wilson_interval(successes: int, trials: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval — honest uncertainty for small samples."""
    if trials == 0:
        return (0.0, 1.0)
    p = successes / trials
    denom = 1 + z * z / trials
    centre = (p + z * z / (2 * trials)) / denom
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


@dataclass
class Reliability:
    trials: int
    passes: int

    @property
    def pass_at_1(self) -> float:
        return self.passes / self.trials if self.trials else 0.0

    def pass_hat_k(self, k: int) -> float:
        """P(all k independent trials pass), tau-bench style estimate."""
        return self.pass_at_1 ** k

    def ci(self) -> tuple[float, float]:
        return wilson_interval(self.passes, self.trials)

    def summary(self) -> str:
        lo, hi = self.ci()
        return (f"pass^1={self.pass_at_1:.1%} (95% CI {lo:.1%}-{hi:.1%}, "
                f"n={self.trials})  pass^8={self.pass_hat_k(8):.1%}")
