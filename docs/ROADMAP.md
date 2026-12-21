# Roadmap & daily loop

## Daily loop (the maintenance contract)
Every day, in order:
1. **Check last log**: CI status, open issues, campaign gate on main.
2. **Run the invariant**: `python -m unittest discover -s tests` +
   `python -m onceguard demo` (keyed contract must stay 100%).
3. **Find one error**: new fault idea, edge case, or failing property seed;
   write the failing test first.
4. **Fix + shrink**: fix it; if a campaign regresses, `onceguard shrink`
   to the minimal fault set before touching code.
5. **Check releases**: MCP spec revisions, Python releases, dependency-free
   means the watch list is spec + stdlib only.
6. **Ship small**: changelog entry every change; no silent behaviour change
   to the guarantee boundary.

## Next milestones
- [ ] Postgres ledger adapter (multi-process exactly-once)
- [ ] MCP Streamable HTTP proxy (stdio shipped)
- [ ] OpenTelemetry GenAI span export (integrate, never dashboard)
- [ ] pytest plugin (`@pytest.mark.onceguard`)
- [ ] GitHub Action wrapper for campaign gates
- [x] Fault packs: split-brain probe
      (quota 429 2026-12-18, batch reorder 2026-12-19, clock skew 2026-12-20,
      split-brain probe 2026-12-21)
- [ ] Adapters: LangGraph, OpenAI Agents SDK, MCP Python SDK examples
- [ ] Public duplicate-rate checks of popular MCP write servers (own
      accounts/sandboxes only, responsible disclosure)
- [ ] PyPI release after API stabilises (0.2)

## Non-goals
Eval dashboards, answer-quality scoring, RAG metrics, injection scanning,
cost accounting — sibling projects cover those; OnceGuard composes with
them instead of absorbing them.
