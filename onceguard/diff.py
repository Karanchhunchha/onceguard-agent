"""Effect-level + trace-level diff: where exactly did behaviour diverge?"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .grader import grade_state
from .models import Trace


@dataclass
class TraceDiff:
    identical: bool
    first_divergence: int | None
    only_in_a: list[str]
    only_in_b: list[str]
    tool_sequence_a: list[str]
    tool_sequence_b: list[str]
    cost_delta_usd: float
    token_delta: int

    def summary(self) -> str:
        if self.identical:
            return "traces behaviourally identical"
        return (f"diverge at event {self.first_divergence}; "
                f"tools A={self.tool_sequence_a} B={self.tool_sequence_b}; "
                f"cost delta ${self.cost_delta_usd:+.4f}, "
                f"token delta {self.token_delta:+d}")


def _shape(trace: Trace) -> list[str]:
    return [f"{e.kind}:{e.name}" for e in trace.events]


def _lcs_diff(a: list[str], b: list[str]) -> tuple[list[str], list[str]]:
    """Longest-common-subsequence diff (DP; traces are small)."""
    m, n = len(a), len(b)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m - 1, -1, -1):
        for j in range(n - 1, -1, -1):
            dp[i][j] = dp[i + 1][j + 1] + 1 if a[i] == b[j] else max(dp[i + 1][j], dp[i][j + 1])
    only_a, only_b, i, j = [], [], 0, 0
    while i < m and j < n:
        if a[i] == b[j]:
            i += 1; j += 1
        elif dp[i + 1][j] >= dp[i][j + 1]:
            only_a.append(a[i]); i += 1
        else:
            only_b.append(b[j]); j += 1
    only_a += a[i:]
    only_b += b[j:]
    return only_a, only_b


def diff_traces(a: Trace, b: Trace) -> TraceDiff:
    shape_a, shape_b = _shape(a), _shape(b)
    divergence = None
    for i, (x, y) in enumerate(zip(shape_a, shape_b)):
        if x != y:
            divergence = i
            break
    if divergence is None and len(shape_a) != len(shape_b):
        divergence = min(len(shape_a), len(shape_b))
    only_a, only_b = _lcs_diff(shape_a, shape_b)
    return TraceDiff(
        identical=(a.signature() == b.signature()),
        first_divergence=divergence, only_in_a=only_a, only_in_b=only_b,
        tool_sequence_a=a.tool_sequence(), tool_sequence_b=b.tool_sequence(),
        cost_delta_usd=round(b.total_cost_usd - a.total_cost_usd, 6),
        token_delta=b.total_tokens - a.total_tokens)


def diff_effects(expected: list[Any], clean_actual: list[Any],
                 faulted_actual: list[Any]) -> str:
    clean = grade_state(expected, clean_actual)
    faulted = grade_state(expected, faulted_actual)
    return (f"clean run:   {clean.summary()}\n"
            f"faulted run: {faulted.summary()}")
