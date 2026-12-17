# OnceGuard Guide — advice for agent builders

## The rule
The model is at-least-once; your write tool must be at-most-once.
Retries come from transport timeouts, framework resume, model duplicate
emission and user re-runs. Prompting cannot fix any of them.

## Checklist before shipping a write tool
1. Label every tool: read / idempotent write / non-idempotent write.
2. Non-idempotent writes get a deterministic idempotency key derived from
   the logical intent, never a fresh UUID per attempt.
3. Persist intent before calling (write-ahead ledger), not after.
4. On unknown outcome (timeout after possible commit), reconcile by
   reading backend state before retrying. Never blind-retry.
5. Pass the key downstream when the provider supports it (e.g. Stripe).
6. Grade against backend state, not the agent's claim of success.
7. Test with fault injection: timeout-after-commit, duplicate delivery,
   late commit, malformed ack. OnceGuard ships these as scenarios.

## Works on another computer?
Yes. Stdlib-only Python >=3.10, no API key, no network needed for tests:
  git clone https://github.com/Karanchhunchha/onceguard-agent
  cd onceguard-agent
  python -m unittest discover -s tests -v
Windows: use `py -m unittest discover -s tests -v`.
Verified fresh-clone 17 Dec 2026: 58/58 tests pass (Python 3.12, Linux).
CI runs on GitHub Actions; cross-platform matrix is on the roadmap.

## Credits / prior art (ideas mixed with credit, code is original)
- Stripe idempotency-key model: client key, saved first response,
  fingerprint check, 24h retention. https://docs.stripe.com/api/idempotent_requests
- tau-bench: grading against backend state and pass^k reliability.
- SkillAlchemy agentsop-llm-tool-idempotency: at-least-once framing.
  https://github.com/agentsope/skillalchemy
- Python packaging / CI matrix practice: PyPA, ruff, mypy, Actions matrix
  across OS x Python versions (roadmap).
No code was copied from these sources; patterns are credited here.
