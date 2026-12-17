"""CLI: demo | campaign | verify | diff | shrink | proxy | doctor

Exit codes: 0 = invariant held, 1 = weakness found, 2 = inconclusive/usage.
"""
from __future__ import annotations

import argparse
import json
import sys

from .campaign import compare_campaigns, run_campaign
from .diff import diff_traces
from .faults import Fault, FaultKind, full_pack
from .models import Trace
from .report import write_report
from .scenarios import guarded_charge_scenario, naive_charge_scenario
from .shrink import ddmin

__version__ = "0.1.0"


def _demo(_args: argparse.Namespace) -> int:
    print("Same agent task (charge INR 499), same faults, two retry policies.\n")
    naive = run_campaign("naive blind-retry agent", naive_charge_scenario,
                         seeds=range(5))
    guarded = run_campaign("OnceGuard + probe (backend has NO idempotency keys)",
                           guarded_charge_scenario, seeds=range(5))
    keyed = run_campaign(
        "OnceGuard + probe + keyed backend (full contract)",
        lambda faults, seed: guarded_charge_scenario(
            faults, seed, keyed_backend=True), seeds=range(5))
    print(naive.summary(), "\n")
    print(guarded.summary(), "\n")
    print(keyed.summary(), "\n")
    print(compare_campaigns(naive, keyed))
    print("\nThe naive agent double-charges and then reports success.")
    print("Guard+probe fixes timeout/error/crash-after-commit. Two faults it")
    print("cannot fix alone: duplicate delivery *below* the guard, and a")
    print("late commit landing after the probe proved absence. Only a")
    print("backend that honours idempotency keys closes those holes. That is")
    print("the exactly-once boundary, stated honestly instead of hidden.")
    return 0 if keyed.gate(1.0) else 1


def _campaign(args: argparse.Namespace) -> int:
    scenario = (guarded_charge_scenario if args.agent == "guarded"
                else naive_charge_scenario)
    faults = full_pack()
    if args.faults != "all":
        wanted = {f.strip() for f in args.faults.split(",")}
        faults = [f for f in faults if f.kind.value in wanted]
        if not faults:
            print(f"no matching faults; choose from "
                  f"{[k.value for k in FaultKind]}", file=sys.stderr)
            return 2
    report = run_campaign(f"{args.agent} charge", scenario, faults=faults,
                          seeds=range(args.seeds))
    print(report.summary())
    if args.report:
        print("report:", write_report(report, args.report))
    return 0 if report.gate(args.min_pass) else 1


def _verify(args: argparse.Namespace) -> int:
    trace = Trace.load(args.trace)
    ok, errors = trace.verify_chain()
    print(f"trace {trace.run_id}: {len(trace.events)} events, "
          f"tools={trace.tool_sequence()}, cost=${trace.total_cost_usd}, "
          f"tokens={trace.total_tokens}")
    if ok:
        print("hash chain: OK (untampered)")
        return 0
    print("hash chain: BROKEN")
    for err in errors:
        print(" -", err)
    return 1


def _diff(args: argparse.Namespace) -> int:
    result = diff_traces(Trace.load(args.a), Trace.load(args.b))
    print(result.summary())
    print("only in A:", result.only_in_a)
    print("only in B:", result.only_in_b)
    return 0 if result.identical else 1


def _shrink(args: argparse.Namespace) -> int:
    all_faults = full_pack()

    def still_fails(subset: list[Fault]) -> bool:
        # Combined-fault run: strike on successive calls.
        combined = [Fault(f.kind, at_call=i + 1) for i, f in enumerate(subset)]
        expected, actual, claimed, fired = naive_charge_scenario(combined, seed=0)
        from .grader import grade_state
        return not grade_state(expected, actual, claimed).passed

    minimal, evals = ddmin(all_faults, still_fails)
    print(f"minimal failing fault set ({evals} evaluations):")
    for fault in minimal:
        print(" -", fault.kind.value)
    return 0


def _proxy(args: argparse.Namespace) -> int:
    from .mcp_proxy import McpFaultProxy, ProxyFault, run_stdio_proxy
    faults = []
    for spec in args.fault or []:
        action, _, at = spec.partition("@")
        faults.append(ProxyFault(action=action, at_call=int(at or 1)))
    proxy = McpFaultProxy(faults=faults,
                          write_tools=set(args.write_tool) if args.write_tool else None)
    return run_stdio_proxy(args.server, proxy)


def _doctor(_args: argparse.Namespace) -> int:
    print(f"onceguard {__version__} | python {sys.version.split()[0]}")
    print("stdlib-only: yes | network needed: no | API key needed: no")
    print("faults:", ", ".join(k.value for k in FaultKind))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="onceguard",
        description="Prove your AI agent never does it twice.")
    parser.add_argument("--version", action="version",
                        version=f"onceguard {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("demo", help="naive vs guarded double-charge demo")
    p = sub.add_parser("campaign", help="run a fault campaign (CI gate)")
    p.add_argument("--agent", choices=["guarded", "naive"], default="guarded")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--faults", default="all")
    p.add_argument("--min-pass", type=float, default=1.0)
    p.add_argument("--report", default="")
    p = sub.add_parser("verify", help="verify a trace hash chain")
    p.add_argument("trace")
    p = sub.add_parser("diff", help="diff two traces")
    p.add_argument("a"); p.add_argument("b")
    sub.add_parser("shrink", help="ddmin-shrink the failing fault set")
    p = sub.add_parser("proxy", help="MCP stdio fault proxy")
    p.add_argument("--fault", action="append",
                   help="action@call e.g. drop_response@1")
    p.add_argument("--write-tool", action="append")
    p.add_argument("server", nargs=argparse.REMAINDER)
    sub.add_parser("doctor", help="environment check")

    args = parser.parse_args(argv)
    handlers = {"demo": _demo, "campaign": _campaign, "verify": _verify,
                "diff": _diff, "shrink": _shrink, "proxy": _proxy,
                "doctor": _doctor}
    return handlers[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
