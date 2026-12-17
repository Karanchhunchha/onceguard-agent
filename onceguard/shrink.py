"""Delta debugging (ddmin): shrink a failing fault set to its minimum.

'My agent double-charged under 6 faults' is not actionable.
'It double-charges under timeout_after_commit alone' is a bug report.
"""
from __future__ import annotations

from typing import Any, Callable, TypeVar

T = TypeVar("T")


def ddmin(items: list[T], still_fails: Callable[[list[T]], bool],
          max_evals: int = 500) -> tuple[list[T], int]:
    """Classic ddmin (Zeller). Returns (minimal failing subset, evals used).

    Precondition: still_fails(items) is True and still_fails([]) is False;
    both are verified, because a shrinker built on a lie produces lies.
    """
    evals = 0

    def test(subset: list[T]) -> bool:
        nonlocal evals
        evals += 1
        if evals > max_evals:
            raise RuntimeError(f"ddmin exceeded {max_evals} evaluations")
        return still_fails(list(subset))

    if not test(items):
        raise ValueError("input does not fail; nothing to shrink")
    if test([]):
        return [], evals

    current = list(items)
    granularity = 2
    while len(current) >= 2:
        chunk = max(1, len(current) // granularity)
        reduced = False
        i = 0
        while i < len(current):
            candidate = current[:i] + current[i + chunk:]
            if candidate and test(candidate):
                current = candidate
                granularity = max(2, granularity - 1)
                reduced = True
            else:
                i += chunk
        if not reduced:
            if granularity >= len(current):
                break
            granularity = min(len(current), granularity * 2)
    # Final 1-minimality pass: no single element may be removable.
    changed = True
    while changed and len(current) > 1:
        changed = False
        for i in range(len(current)):
            candidate = current[:i] + current[i + 1:]
            if test(candidate):
                current = candidate
                changed = True
                break
    return current, evals
