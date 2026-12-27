"""QEDFY ActionProvider for Coinbase AgentKit.

Adds a pre-execution treasury check to any AgentKit agent that moves money on Base:
before a payout, the agent asks QEDFY for an ALLOW/BLOCK verdict backed by a 332-byte
Ed25519 receipt (M4CALL01) signed inside an Intel TDX enclave. Pay-per-call over x402
(0.25 USDC on Base). No account, no API key, no KYC. QEDFY never stores the agent's data.

Payment reuses the audited `qedfy-mcp` client (>= 0.1.10), which signs the x402 payment
(EIP-3009 USDC) ONCE from a self-custody payer key and pays the enclave directly. If the node is
settling or briefly unavailable, the signed payment is kept and the next call with the same input
re-sends the same signature, never a new one. Payer key via env:
    QEDFY_AGENT_PRIVATE_KEY=0x...        (or)
    QEDFY_AGENT_KEY_FILE=/path/to/hex.key
A CDP-managed-wallet payment path (sign via the AgentKit WalletProvider) is on the roadmap.
"""
from __future__ import annotations
from typing import Any
import json

from pydantic import BaseModel, Field

# AgentKit is an optional runtime dep: the package imports and unit-tests without it
# (same approach as other community ActionProviders), using light stubs.
try:  # pragma: no cover
    from coinbase_agentkit import ActionProvider, create_action  # type: ignore
    from coinbase_agentkit.network import Network  # type: ignore
    _HAVE_AGENTKIT = True
except Exception:  # stubs so import + logic tests work without coinbase-agentkit
    _HAVE_AGENTKIT = False

    class ActionProvider:  # type: ignore
        def __init__(self, name: str, action_providers: list): self._name = name

    def create_action(*, name: str, description: str, schema):  # type: ignore
        def deco(fn):
            fn._qedfy_action = {"name": name, "description": description, "schema": schema}
            return fn
        return deco

    class Network:  # type: ignore
        pass

PRICE_USDC = "0.25"


class ReserveFloorArgs(BaseModel):
    """Pre-execution reserve-floor check: will the reserve stay above its floor across scenarios?"""
    unit: str = Field("USDC_micro", description="Unit label for the amounts, e.g. USDC_micro or token_budget.")
    reserve: int = Field(..., description="Current reserve/balance (in `unit`).")
    floor: int = Field(..., description="Minimum reserve that must always hold (in `unit`).")
    scenarios: list[list[int]] = Field(..., description="List of outflow/inflow scenarios to test, each a list of signed deltas.")


class MaxSafePayoutArgs(BaseModel):
    """Largest single payout that keeps the reserve at or above its floor (local, free)."""
    reserve: int = Field(..., description="Current reserve/balance in atomic units (USDC_micro: 1 USDC = 1_000_000).")
    floor: int = Field(..., description="Minimum reserve that must always hold, same unit.")
    other_outflows: list[int] = Field(default_factory=list, description="Other planned outflows before this payout (inflows negative), same unit.")


class QedfyActionProvider(ActionProvider):
    """QEDFY pre-execution verification actions for AgentKit agents on Base."""

    def __init__(self) -> None:
        super().__init__("qedfy", [])

    # --- free, read-only: is the service open? ---
    @create_action(
        name="qedfy_status",
        description="Check whether the QEDFY verification service is live (free, no payment). "
                    "Returns open/paused and the node attestation. Call before a paid check.",
        schema=type("EmptyArgs", (BaseModel,), {}),
    )
    def qedfy_status(self, args: dict[str, Any]) -> str:
        try:
            import qedfy_mcp.client as C
            s = C.status()
            return json.dumps({"open": s.get("open"), "service": "QEDFY", "price_usdc": PRICE_USDC})
        except Exception as e:  # noqa: BLE001
            return f"QEDFY status unavailable: {e}"

    # --- free, local: largest payout that keeps the floor ---
    @create_action(
        name="qedfy_max_safe_payout",
        description="Free and local, no payment and no network call. Returns the largest single payout that keeps "
                    "the reserve at or above its floor (atomic units). Plain arithmetic, not a signed verdict; "
                    "use qedfy_preflight_check for a signed ALLOW/BLOCK.",
        schema=MaxSafePayoutArgs,
    )
    def qedfy_max_safe_payout(self, args: dict[str, Any]) -> str:
        try:
            import qedfy_mcp.client as C
            a = args if isinstance(args, dict) else args.model_dump()
            r = C.max_safe_payout(int(a["reserve"]), int(a["floor"]), list(a.get("other_outflows") or []))
            return json.dumps({"max_safe_payout": r["max_safe_payout"], "signed": False, "charged": False})
        except Exception as e:  # noqa: BLE001
            return f"QEDFY max safe payout failed: {e}"

    # --- paid: pre-execution verdict + signed receipt ---
    @create_action(
        name="qedfy_preflight_check",
        description=(
            "Before moving treasury funds, get a QEDFY ALLOW/BLOCK verdict that the reserve stays "
            "above its floor across the given scenarios. Costs " + PRICE_USDC + " USDC on Base (x402), "
            "paid automatically from the configured payer key. Returns the verdict and a verifiable "
            "Ed25519 receipt hash (M4CALL01). BLOCK means do NOT execute the payout."
        ),
        schema=ReserveFloorArgs,
    )
    def qedfy_preflight_check(self, args: dict[str, Any]) -> str:
        try:
            import qedfy_mcp.client as C
        except Exception as e:  # noqa: BLE001
            return f"QEDFY client not installed (pip install qedfy-mcp): {e}"
        a = args if isinstance(args, dict) else args.model_dump()
        body = json.dumps({
            "kind": "time_reserve_netting",
            "graph": {"unit": a.get("unit", "USDC_micro"), "reserve": int(a["reserve"]),
                      "floor": int(a["floor"]), "scenarios": a["scenarios"]},
        }, separators=(",", ":")).encode()
        try:
            r = C.check(body)
        except Exception as e:  # noqa: BLE001
            return json.dumps({
                "safe_to_execute": False,
                "error": f"QEDFY check failed: {e}",
                "note": "If a payment was already signed it is kept: calling qedfy_preflight_check again with the "
                        "same input re-sends the same signature and cannot charge twice. Do not execute the payout.",
            })
        if r.get("pending"):
            return json.dumps({
                "safe_to_execute": False,
                "payment_state": "pending",
                "status": r.get("status"),
                "note": "Payment signed once and kept. Call qedfy_preflight_check again with the SAME input: it re-sends "
                        "the same signature, never a new one. Do not execute the payout until you get ALLOW.",
            })
        verdict = r.get("verdict") or (r.get("result") or {}).get("verdict")
        if verdict is None:
            return json.dumps({"safe_to_execute": False, "error": "QEDFY returned no verdict",
                               "detail": json.dumps(r)[:300]})
        return json.dumps({
            "verdict": verdict,
            "safe_to_execute": verdict == "ALLOW",
            "receipt_sha256": r.get("receipt_sha256"),
            "price_usdc": PRICE_USDC,
            "note": "Verify the receipt offline with @qedfy/verify or qedfy-mcp. BLOCK = do not execute.",
        })

    def supports_network(self, network: "Network") -> bool:
        fam = getattr(network, "protocol_family", "evm")
        cid = str(getattr(network, "chain_id", "8453"))
        return fam == "evm" and cid == "8453"  # Base mainnet


def qedfy_action_provider() -> QedfyActionProvider:
    """Factory: pass the result into AgentKit's `action_providers=[...]`."""
    return QedfyActionProvider()
