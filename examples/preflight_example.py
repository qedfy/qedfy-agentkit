"""Minimal example: add the QEDFY pre-execution check to an AgentKit agent.

Run:
    export QEDFY_AGENT_PRIVATE_KEY=0x...        # funded Base wallet (USDC)
    python examples/preflight_example.py

This calls the provider action directly (no LLM) to show the full round-trip:
a real paid check against the live service and the signed verdict it returns.
"""
import json
from qedfy_agentkit import qedfy_action_provider

p = qedfy_action_provider()

print("status:", p.qedfy_status({}))

# A payout we want to vet: reserve 100, floor 10, one scenario of outflows.
out = p.qedfy_preflight_check({
    "unit": "USDC_micro",
    "reserve": 100_000_000,   # 100 USDC
    "floor": 20_000_000,      # 20 USDC floor
    "scenarios": [[-70_000_000]],  # a 70 USDC payout
})
res = json.loads(out)
print("verdict:", res["verdict"], "| safe_to_execute:", res["safe_to_execute"])
print("receipt_sha256:", res.get("receipt_sha256"))
if not res["safe_to_execute"]:
    print(">> BLOCK — do NOT execute this payout.")
