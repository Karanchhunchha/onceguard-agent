# OnceGuard — prove your AI agent never does it twice

<p align="center"><img src="assets/hero.svg" alt="OnceGuard — prove your AI agent never does it twice" width="100%"></p>

<p align="center"><b>Your agent retried. Your customer paid twice.</b><br>OnceGuard fault-injects your agent's write tools, reconciles ambiguous outcomes before any retry, and grades what actually landed in the backend.</p>


```bash
pip install git+https://github.com/Karanchhunchha/onceguard-agent
onceguard demo   # 30 seconds, no API key
```


![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-0-green)
![License](https://img.shields.io/badge/license-MIT-green)
[![CI](https://github.com/Karanchhunchha/onceguard-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Karanchhunchha/onceguard-agent/actions/workflows/ci.yml)

Your agent charges a customer. The tool call **times out after committing**.
Your framework does what every framework does by default: it retries.
The customer is charged **twice** — and the agent reports success.

OnceGuard is the missing layer between an AI agent and its write tools:

1. **Fault injection** — deterministic, seeded faults at the tool boundary
   (timeout-after-commit, duplicate delivery, late commit, error-after-commit,
   partial batch, malformed ack, injected tool output, crash-after-ack,
   quota 429, batch reorder, clock skew).
2. **Intent ledger + runtime guard** — every write intent is canonicalised,
   keyed, and tracked through `PENDING → COMMITTED / FAILED / UNKNOWN →
   RECONCILED_*`. Ambiguous outcomes are **reconciled before any retry**,
   never blind-retried.
3. **Backend-state grading** — campaigns are judged against what actually
   landed in the database/ledger, not what the agent claimed. Reports
   `pass^1`, `pass^8`, duplicate-effect rate and false-success rate with
   Wilson confidence intervals.
4. **MCP fault proxy** — sit between an MCP client and server, drop/duplicate/
   delay `tools/call` responses for write tools, prove the consequence.
5. **Delta-debugging shrinker** — shrink a failing fault set to the minimal
   reproduction (`ddmin`), so a bug report says one fault, not six.

Zero dependencies. No API key. Stdlib-only Python ≥ 3.10.

## The demo (30 seconds)

```bash
git clone https://github.com/Karanchhunchha/onceguard-agent
cd onceguard-agent
python -m onceguard demo
```

Same task (charge ₹499 once), same 11 faults + clean, 60 state-graded runs each:

| Agent | pass^1 | pass^8 | duplicate rate | false-success |
|---|---:|---:|---:|---:|
| Naive blind-retry (framework default) | 58.3% | 1.3% | **41.7%** | **41.7%** |
| OnceGuard + read-back probe | 83.3% | 23.3% | 16.7% | 16.7% |
| OnceGuard + probe + keyed backend | **100.0%** | **100.0%** | **0.0%** | **0.0%** |

Full reproducible benchmark (240 runs/policy): [`benchmarks/RESULTS.md`](benchmarks/RESULTS.md)

## Why 83.3%, not 100%, without backend keys — the honest boundary

True exactly-once is impossible if the tool contract gives you nothing.
Two faults cannot be fixed from the client side alone:

- **Duplicate delivery below the guard** — the transport delivers the same
  call twice inside one execution; only a backend honouring idempotency
  keys can collapse it.
- **Late commit** — the probe correctly proves absence, you retry, and then
  the original commit lands. Without keys, both effects exist.

OnceGuard states this boundary in code, docs and demo output instead of
hiding it. With either contract support (idempotency keys) **or** a
read-back probe, every ambiguous-ack fault is handled; with both, the
campaign is 100%.

## Use it on your own tool

```python
from onceguard import IntentLedger, OnceGuard

guard = OnceGuard(ledger=IntentLedger("onceguard-ledger.db"), scope="payments")

result = guard.execute(
    "charge",
    {"to": "vendor-42", "amount": 499, "currency": "INR"},   # the intent
    lambda idempotency_key=None: payments.charge(
        to="vendor-42", amount=499, idempotency_key=idempotency_key),
    probe=lambda intent: payments.find_charge(intent),       # read-back
    supports_idempotency_key=True,
)
# Retry this whole block after a timeout/crash/restart:
# the ledger deduplicates or reconciles. It never double-charges.
```

Decorator form, MCP proxy, trace recording and campaign APIs:
[`examples/`](examples/) · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

## CLI

```bash
python -m onceguard demo                          # naive vs guarded
python -m onceguard campaign --agent guarded --seeds 20 --report report.md
python -m onceguard campaign --agent naive --min-pass 0.9   # CI gate, exit 1
python -m onceguard shrink                        # minimal failing fault set
python -m onceguard verify trace.jsonl            # hash-chain tamper check
python -m onceguard diff clean.jsonl faulted.jsonl
python -m onceguard proxy --fault drop_response@1 -- python your_mcp_server.py
python -m onceguard doctor
```

Exit codes: `0` invariant held · `1` weakness found · `2` inconclusive/usage.
Reports: Markdown, JSON, JUnit XML (CI), self-contained HTML.

## Architecture

```mermaid
flowchart LR
    A[AI agent] --> G[OnceGuard<br/>intent ledger]
    G -->|idempotency key| T[Write tool / MCP server]
    G -->|probe: reconcile| T
    F[Fault injector /<br/>MCP proxy] -. breaks acks .-> T
    T --> S[(Backend state)]
    S --> GR[State grader<br/>pass^k, duplicate rate]
    G --> TR[Hash-chained trace]
```

Deep dive: [architecture](docs/ARCHITECTURE.md) ·
[guarantee & threat model](docs/GUARANTEE.md) ·
[research notes](docs/RESEARCH.md) · [roadmap & daily loop](docs/ROADMAP.md)

## What this is not

Not another eval dashboard, observability platform, prompt-injection scanner
or RAG evaluator — those lanes are well served (Langfuse, promptfoo,
DeepEval, garak, RAGAS). OnceGuard answers one question those tools don't:
**when the ack is lost, did the effect happen exactly once — and can you
prove it from backend state?** It composes with them: emit traces to your
observability stack, gate releases with campaigns in CI.

## Development

```bash
python -m unittest discover -s tests -v   # 69 tests incl. property tests
python benchmarks/run_benchmark.py        # regenerate RESULTS.md
```

Property tests assert the core invariant over 60 seeded random fault
sequences: with a keyed backend, committed effects per intent ≤ 1, always —
including across ledger restarts.

## Author

**Karan Chhunchha** — AI systems builder (agents · RAG · MCP · harness
engineering · AI security). Exactly-once or it didn't happen.
[GitHub](https://github.com/Karanchhunchha) ·
[karanchhunchha.in](https://karanchhunchha.in) ·
[The Dev Harness blog](https://thedevharness.blogspot.com)

MIT licensed. Issues and fault packs welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md).
