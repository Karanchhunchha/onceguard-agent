"""Minimal MCP-style stdio JSON-RPC server with a write tool.

Run it behind the fault proxy:
  onceguard proxy --fault drop_response@1 -- python examples/mcp_server_demo.py
Then send a tools/call for charge_card twice (client retry after timeout)
and watch the ledger file: without a guard the charge lands twice.
"""
import json
import sys

from onceguard.backends import PaymentsBackend

backend = PaymentsBackend(path="mcp-demo-ledger.db", keyed=False)

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    if msg.get("method") == "tools/list":
        result = {"tools": [{"name": "charge_card",
                             "description": "Charge a customer (WRITE)"},
                            {"name": "search_docs",
                             "description": "Search docs (read)"}]}
    elif msg.get("method") == "tools/call":
        params = msg.get("params") or {}
        args = params.get("arguments") or {}
        if params.get("name") == "charge_card":
            result = backend.charge(to=args.get("to", "vendor-42"),
                                    amount=float(args.get("amount", 499)))
        else:
            result = {"docs": []}
    else:
        result = {}
    print(json.dumps({"jsonrpc": "2.0", "id": msg.get("id"),
                      "result": result}), flush=True)
