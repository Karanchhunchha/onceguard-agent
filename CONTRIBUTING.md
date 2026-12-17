# Contributing

1. Failing test first. Reliability claims without a test are marketing.
2. New faults go in `onceguard/faults.py` with a campaign cell proving the
   naive agent fails and the guarded agent's behaviour is stated honestly
   (including "cannot fix without backend contract" where true).
3. Never weaken the guarantee boundary in docs/GUARANTEE.md to make a
   number look better.
4. Stdlib only. No new dependencies without a written reason in the PR.
5. Run: `python -m unittest discover -s tests -v && python -m onceguard demo`
