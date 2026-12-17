# Architecture

## Problem
Tool-calling agents retry. Retrying a *read* is free; retrying a *write*
whose acknowledgement was lost duplicates the effect (double charge, double
email, double deploy). Frameworks retry blindly because they cannot
distinguish "failed" from "committed but unacknowledged".

## Components
| Module | Job |
|---|---|
| `ledger.py` | Canonical intent -> deterministic key; SQLite intent ledger; state machine PENDING/COMMITTED/FAILED/UNKNOWN/RECONCILED_*; transition audit log |
| `guard.py` | Runtime guard: dedupe committed intents, serialise same-intent callers, reconcile UNKNOWN via probe before retry, surface UnknownOutcome instead of guessing |
| `faults.py` | Seeded fault injection at the tool boundary; triggered-fault recording; late-commit queue; stale-probe wrapper |
| `backends.py` | Real-state demo backends (payments/mail/deploy on SQLite), naive vs idempotency-keyed modes |
| `grader.py` | Backend-state grading (duplicated/missing/unexpected/false-success), pass^k, Wilson CI |
| `campaign.py` | Fault x seed matrix; discards runs where the fault never fired; CI gate |
| `mcp_proxy.py` | MCP JSON-RPC fault proxy (drop/duplicate/error/delay write-tool responses); pure transform core + stdio pump |
| `models.py`/`recorder.py` | Hash-chained event-sourced traces, virtual clock, secret/PII redaction before persistence |
| `diff.py` | Trace diff (LCS) + effect diff: clean vs faulted |
| `shrink.py` | ddmin delta debugging: minimal failing fault set |
| `report.py` | Markdown/JSON/JUnit/HTML campaign reports |
| `cli.py` | demo/campaign/verify/diff/shrink/proxy/doctor; exit 0/1/2 |

## Intent canonicalisation
Models paraphrase retries ("Vendor-42", 499.0, extra request_id). The intent
key is computed over a canonical form: volatile fields dropped, whitespace
collapsed, strings lower-cased, integral floats normalised, dict keys sorted.
List order is preserved (batch order can matter). Scope separates tenants/
environments so the same intent in staging and prod never collides.

## State machine
```
PENDING --success--> COMMITTED (terminal, deduplicated forever)
PENDING --definite failure--> FAILED (retry allowed)
PENDING --timeout/crash/5xx--> UNKNOWN
UNKNOWN --probe finds effect--> RECONCILED_COMMITTED (terminal)
UNKNOWN --probe proves absence--> RECONCILED_ABSENT (retry allowed)
UNKNOWN --no probe / probe unsure--> UnknownOutcome raised; retry BLOCKED
```
Committed states are terminal in the ledger itself: a transition out of
COMMITTED raises, so even buggy caller code cannot resurrect an intent.

## Design choices
- **Stdlib only**: a reliability tool must not add supply-chain risk or an
  API-key dependency to the thing it protects.
- **SQLite ledger**: survives process restart (tested); one file, no server.
- **State grading over transcript grading** (tau-bench lesson): the agent's
  claim is data, the backend is truth.
- **Triggered-fault verification** (AgentChaos lesson): runs where the fault
  never fired are discarded, never counted as passes.
- **Honest guarantee boundary**: see GUARANTEE.md.
