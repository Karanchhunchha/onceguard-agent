# Research notes (why this wedge)

Landscape checked Dec 2026 (GitHub search + public roundups; star counts
approximate and re-verified before any public claim):

- **Observe/evaluate/red-team is owned**: Langfuse, MLflow, promptfoo,
  Opik, DeepEval, RAGAS, Phoenix, garak, Inspect — 3k-38k stars each.
  Building another dashboard/eval harness would be a clone.
- **MCP protocol testing is owned**: official Inspector + conformance,
  MCPJam — they answer "does the server speak MCP correctly?", not "did
  the write land exactly once when the ack was lost?"
- **Generic replay/chaos flooded in late 2026**: multiple new record/replay
  and fault-injection repos with near-identical pitches. Pitching
  "deterministic replay + fault injection" generically is undifferentiated.
- **The open wedge**: consequence verification + a runtime fix.
  Research signal: studies of ambiguous tool outcomes report frontier
  models duplicating writes in a majority of unobservable-outcome episodes,
  idempotency keys cutting duplicates sharply, and agents claiming success
  after duplicating. tau-bench grades final DB state and introduced pass^k.
  Conclusion: the fix lives in the tool contract/harness, not the model.

Patterns borrowed (not code): promptfoo declarative CI gates; Inspect
Task/Solver/Scorer separation; garak probe registry -> fault-pack registry;
tau-bench state grading + pass^k; AgentChaos triggered-fault verification;
cassette scrubbing before persistence.

Differentiation vs closest neighbours: real MCP/tool proxy + runtime guard
+ backend-state grading in one stdlib package, versus simulation-only or
measurement-only tools. If it ever drifts into "another simulator", it has
lost the wedge — this file is the reminder.
