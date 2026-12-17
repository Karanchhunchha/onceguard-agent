#!/usr/bin/env bash
# OnceGuard daily loop: check -> test -> demo gate -> report.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== tests =="
python3 -m unittest discover -s tests
echo "== demo gate (keyed contract must be 100%) =="
python3 -m onceguard demo > /tmp/onceguard-demo.txt && tail -5 /tmp/onceguard-demo.txt
echo "== campaign (guarded, 10 seeds) =="
python3 -m onceguard campaign --agent guarded --seeds 10 --min-pass 0.8
echo "daily loop OK: $(date -Is)"
