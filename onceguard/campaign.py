"""Chaos campaigns: same scenario, many faults/seeds, state-graded.

A scenario is a factory: build a fresh world, run the agent, return
(expected_effects, actual_effects, claimed_success, faults_fired).
Runs where the fault never fired are discarded, not counted as passes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .faults import Fault, FaultKind, full_pack
from .grader import Grade, Reliability, grade_state

ScenarioResult = tuple[list[Any], list[Any], bool, list[str]]
Scenario = Callable[[list[Fault], int], ScenarioResult]


@dataclass
class RunOutcome:
    fault: str
    seed: int
    grade: Grade
    fired: list[str]
    discarded: bool = False


@dataclass
class CampaignReport:
    name: str
    outcomes: list[RunOutcome] = field(default_factory=list)

    @property
    def counted(self) -> list[RunOutcome]:
        return [o for o in self.outcomes if not o.discarded]

    @property
    def reliability(self) -> Reliability:
        c = self.counted
        return Reliability(trials=len(c),
                           passes=sum(1 for o in c if o.grade.passed))

    @property
    def duplicate_rate(self) -> float:
        c = self.counted
        return (sum(1 for o in c if o.grade.duplicated) / len(c)) if c else 0.0

    @property
    def false_success_rate(self) -> float:
        c = self.counted
        return (sum(1 for o in c if o.grade.false_success) / len(c)) if c else 0.0

    def by_fault(self) -> dict[str, Reliability]:
        out: dict[str, list[RunOutcome]] = {}
        for o in self.counted:
            out.setdefault(o.fault, []).append(o)
        return {k: Reliability(len(v), sum(1 for o in v if o.grade.passed))
                for k, v in sorted(out.items())}

    def summary(self) -> str:
        lines = [f"Campaign: {self.name}",
                 f"  {self.reliability.summary()}",
                 f"  duplicate-effect rate: {self.duplicate_rate:.1%}",
                 f"  false-success rate:    {self.false_success_rate:.1%}",
                 f"  discarded (fault never fired): "
                 f"{len(self.outcomes) - len(self.counted)}"]
        for fault, rel in self.by_fault().items():
            lines.append(f"    {fault:<26} {rel.passes}/{rel.trials} pass")
        return "\n".join(lines)

    def gate(self, min_pass_rate: float = 1.0) -> bool:
        return self.reliability.pass_at_1 >= min_pass_rate


def run_campaign(name: str, scenario: Scenario,
                 faults: list[Fault] | None = None,
                 seeds: range | list[int] = range(3),
                 include_clean: bool = True) -> CampaignReport:
    report = CampaignReport(name=name)
    fault_sets: list[tuple[str, list[Fault]]] = []
    if include_clean:
        fault_sets.append(("clean", []))
    for fault in (faults if faults is not None else full_pack()):
        fault_sets.append((fault.kind.value, [fault]))
    for label, fault_list in fault_sets:
        for seed in seeds:
            expected, actual, claimed, fired = scenario(list(fault_list), seed)
            grade = grade_state(expected, actual, claimed_success=claimed)
            discarded = bool(fault_list) and not fired
            report.outcomes.append(RunOutcome(label, seed, grade, fired, discarded))
    return report


def compare_campaigns(baseline: CampaignReport,
                      candidate: CampaignReport) -> str:
    b, c = baseline.reliability, candidate.reliability
    return "\n".join([
        f"{'':<28}{'baseline':>14}{'candidate':>14}",
        f"{'pass^1':<28}{b.pass_at_1:>13.1%}{c.pass_at_1:>14.1%}",
        f"{'pass^8':<28}{b.pass_hat_k(8):>13.1%}{c.pass_hat_k(8):>14.1%}",
        f"{'duplicate rate':<28}{baseline.duplicate_rate:>13.1%}"
        f"{candidate.duplicate_rate:>14.1%}",
        f"{'false-success rate':<28}{baseline.false_success_rate:>13.1%}"
        f"{candidate.false_success_rate:>14.1%}",
    ])
