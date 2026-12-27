# API reference — qedfy-agentkit

Generated from the source. Every public function, class and constant is listed with its signature and docstring.

## `provider.py`

### `PRICE_USDC`

```python
PRICE_USDC = '0.25'
```

### `ReserveFloorArgs`

Pre-execution reserve-floor check: will the reserve stay above its floor across scenarios?

```python
class ReserveFloorArgs(BaseModel):
    unit: str = Field('USDC_micro', description='Unit label for the amounts, e.g. USDC_micro or token_budget.')
    reserve: int = Field(..., description='Current reserve/balance (in `unit`).')
    floor: int = Field(..., description='Minimum reserve that must always hold (in `unit`).')
    scenarios: list[list[int]] = Field(..., description='List of outflow/inflow scenarios to test, each a list of signed deltas.')

```

### `MaxSafePayoutArgs`

Largest single payout that keeps the reserve at or above its floor (local, free).

```python
class MaxSafePayoutArgs(BaseModel):
    reserve: int = Field(..., description='Current reserve/balance in atomic units (USDC_micro: 1 USDC = 1_000_000).')
    floor: int = Field(..., description='Minimum reserve that must always hold, same unit.')
    other_outflows: list[int] = Field(default_factory=list, description='Other planned outflows before this payout (inflows negative), same unit.')

```

### `QedfyActionProvider`

QEDFY pre-execution verification actions for AgentKit agents on Base.

```python
class QedfyActionProvider(ActionProvider):
    def qedfy_status(self, args: dict[str, Any]) -> str: ...
    def qedfy_max_safe_payout(self, args: dict[str, Any]) -> str: ...
    def qedfy_preflight_check(self, args: dict[str, Any]) -> str: ...
    def supports_network(self, network: 'Network') -> bool: ...
```

### `qedfy_action_provider`

Factory: pass the result into AgentKit's `action_providers=[...]`.

```python
def qedfy_action_provider() -> QedfyActionProvider: ...
```
