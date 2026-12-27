# qedfy-agentkit

[![PyPI](https://img.shields.io/pypi/v/qedfy-agentkit)](https://pypi.org/project/qedfy-agentkit/) [![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/qedfy/qedfy-agentkit) [![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/qedfy/qedfy-agentkit/badge)](https://scorecard.dev/viewer/?uri=github.com/qedfy/qedfy-agentkit)

⭐ **If QEDFY is useful to you, please star this repository** — it helps other agent builders find it. Try a receipt check in your browser: https://qedfy.com/verify.html

A **Coinbase AgentKit ActionProvider** that gives any money-moving agent on Base a
pre-execution safety check: before a payout, the agent asks **QEDFY** for an
**ALLOW / BLOCK** verdict backed by a 332-byte **Ed25519 receipt (M4CALL01)** signed
inside an **Intel TDX** enclave.

- **Pay-per-call over x402** — 0.25 USDC on Base. No account, no API key, no KYC.
- **Non-custodial** — QEDFY never holds your funds and never stores your request data.
- **Verifiable** — every verdict comes with a receipt you can verify offline with `@qedfy/verify`.

This is a voluntary, opt-in integration. Nothing is embedded in your agent without your code calling it.

## Install

```
pip install "qedfy-agentkit[agentkit]"
```

## Payer key

Payment reuses the audited `qedfy-mcp` client (>= 0.1.10), which signs the x402 payment (EIP-3009 USDC)
from a self-custody payer wallet you provide via env — a wallet holding USDC on Base:

```
export QEDFY_AGENT_PRIVATE_KEY=0x...        # or:
export QEDFY_AGENT_KEY_FILE=/path/to/hex.key
```

A CDP-managed-wallet path (signing via the AgentKit `WalletProvider`) is on the roadmap.

**Signed once, never twice.** The payment goes straight to the QEDFY enclave and is signed once. If the node is still settling
or briefly unavailable, the result says `payment_state: pending`; call `qedfy_preflight_check` again with the same input —
it re-sends the same signature and cannot charge twice.

## Use

```python
from coinbase_agentkit import AgentKit, AgentKitConfig
from qedfy_agentkit import qedfy_action_provider

agent_kit = AgentKit(AgentKitConfig(
    wallet_provider=your_wallet_provider,       # funded Base wallet
    action_providers=[
        qedfy_action_provider(),                # adds qedfy_status, qedfy_max_safe_payout, qedfy_preflight_check
        # ...your other providers
    ],
))
```

### Actions

| Action | Cost | What it does |
|---|---|---|
| `qedfy_status` | free | Is the service live? Returns open/paused + price. |
| `qedfy_max_safe_payout` | free, local | Largest payout that keeps `reserve - payout >= floor` (arithmetic, not a signed verdict). |
| `qedfy_preflight_check` | 0.25 USDC | ALLOW/BLOCK that a reserve stays above its floor across given scenarios, with a signed receipt. **BLOCK = do not execute the payout.** |

`qedfy_preflight_check` arguments: `reserve` (int), `floor` (int), `scenarios` (list of signed-delta lists),
optional `unit` (default `USDC_micro`).

## What QEDFY checks (public request kinds)

`time_reserve_netting` · `backing_roots` · `ledger_conservation` — treasury-safety invariants
evaluated pre-execution. QEDFY returns only a verdict + receipt; it never sees or keeps your
private strategy.

## Links

- Service: https://qedfy.com · Docs for agents: https://qedfy.com/llms.txt · Paid calls: the Intel TDX enclave `https://p8090.m357.opf-mainnet-rofl-35.rofl.app`
- Verify a receipt: `@qedfy/verify` (JSR) / `qedfy-verify` (PyPI)

## Documentation

- [FAQ](docs/FAQ.md) — what QEDFY checks, price, verdicts, receipts, “signed once, never twice”
- [API reference](docs/API.md) — every exported function, type and option
- [Troubleshooting](docs/TROUBLESHOOTING.md) — every error message and what to do
- Spec for agents: https://qedfy.com/llms-full.txt · OpenAPI: https://qedfy.com/openapi.json
