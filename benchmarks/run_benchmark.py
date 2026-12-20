"""Reproducible benchmark: naive vs guard+probe vs full contract.

Writes benchmarks/RESULTS.md. Deterministic seeds; no network, no API key.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from onceguard.campaign import compare_campaigns, run_campaign
from onceguard.report import campaign_markdown
from onceguard.scenarios import guarded_charge_scenario, naive_charge_scenario

SEEDS = range(20)

naive = run_campaign("naive blind-retry", naive_charge_scenario, seeds=SEEDS)
probe = run_campaign("guard + probe (unkeyed backend)",
                     guarded_charge_scenario, seeds=SEEDS)
keyed = run_campaign("guard + probe + keyed backend",
                     lambda f, s: guarded_charge_scenario(f, s, keyed_backend=True),
                     seeds=SEEDS)

out = ["# Benchmark results (deterministic, seeds 0-19)", "",
       "Task: charge INR 499 once. 11 faults + clean, state-graded.", "",
       "```", compare_campaigns(naive, keyed), "```", "",
       campaign_markdown(naive), campaign_markdown(probe),
       campaign_markdown(keyed)]
path = os.path.join(os.path.dirname(__file__), "RESULTS.md")
with open(path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
print(naive.summary(), "\n")
print(probe.summary(), "\n")
print(keyed.summary())
print("\nwrote", path)
