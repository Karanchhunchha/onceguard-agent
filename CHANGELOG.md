# Changelog

## 0.1.0 — 2026-12-17
- Intent ledger (SQLite) + canonical intent keys + state machine
- OnceGuard runtime guard: dedupe, reconcile-before-retry, UnknownOutcome
- 11 deterministic faults; triggered-fault verification; late-commit queue
- Backend-state grader: pass^1/pass^8, duplicate & false-success rates, Wilson CI
- Chaos campaigns with CI gate; Markdown/JSON/JUnit/HTML reports
- MCP stdio fault proxy (drop/duplicate/error/delay write responses)
- Hash-chained traces + recorder + redaction; trace/effect diff
- ddmin shrinker for minimal failing fault sets
- Demo backends (payments/mail/deploy), naive-vs-guarded demo, benchmark
- 58 tests incl. property tests over seeded random fault sequences
