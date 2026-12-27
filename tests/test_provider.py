"""Unit tests — run without coinbase-agentkit and without network (qedfy-mcp is faked)."""
import sys, types, json, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def _fake_client(verdict="ALLOW"):
    m = types.ModuleType("qedfy_mcp.client")
    m.status = lambda: {"open": True}
    m.max_safe_payout = lambda reserve, floor, others=None: {"max_safe_payout": max(0, reserve - floor - sum(others or [])), "client_computed": True}
    if verdict == "PENDING":
        m.check = lambda body, *a, **k: {"status": 503, "pending": True, "payment_kept": True}
    elif verdict == "RAISE":
        def boom(body, *a, **k):
            raise RuntimeError("network down")
        m.check = boom
    else:
        m.check = lambda body, *a, **k: {"verdict": verdict,
                                     "receipt_sha256": "9c0941577f4cdeb719e5d4f857b31c560611aa98d30aea97da359872d0ee0d9e",
                                     "result": {"verdict": verdict}}
    pkg = types.ModuleType("qedfy_mcp"); pkg.client = m
    sys.modules["qedfy_mcp"] = pkg
    sys.modules["qedfy_mcp.client"] = m
    return m


def test_import_and_factory():
    from qedfy_agentkit import qedfy_action_provider, QedfyActionProvider
    p = qedfy_action_provider()
    assert isinstance(p, QedfyActionProvider)


def test_supports_only_base_mainnet():
    from qedfy_agentkit import qedfy_action_provider
    p = qedfy_action_provider()
    class N: protocol_family = "evm"; chain_id = "8453"
    class O: protocol_family = "evm"; chain_id = "1"
    assert p.supports_network(N()) is True
    assert p.supports_network(O()) is False


def test_allow_check():
    _fake_client("ALLOW")
    from qedfy_agentkit import qedfy_action_provider
    p = qedfy_action_provider()
    out = json.loads(p.qedfy_preflight_check({"reserve": 100, "floor": 10, "scenarios": [[20, -5, 30]]}))
    assert out["verdict"] == "ALLOW" and out["safe_to_execute"] is True
    assert out["receipt_sha256"].startswith("9c0941")


def test_block_check():
    _fake_client("BLOCK")
    from qedfy_agentkit import qedfy_action_provider
    p = qedfy_action_provider()
    out = json.loads(p.qedfy_preflight_check({"reserve": 5, "floor": 10, "scenarios": [[-100]]}))
    assert out["verdict"] == "BLOCK" and out["safe_to_execute"] is False


def test_status():
    _fake_client()
    from qedfy_agentkit import qedfy_action_provider
    p = qedfy_action_provider()
    out = json.loads(p.qedfy_status({}))
    assert out["open"] is True and out["price_usdc"] == "0.25"



def test_max_safe_payout_local():
    _fake_client()
    from qedfy_agentkit import qedfy_action_provider
    out = json.loads(qedfy_action_provider().qedfy_max_safe_payout({"reserve": 100_000_000_000, "floor": 20_000_000_000}))
    assert out == {"max_safe_payout": 80_000_000_000, "signed": False, "charged": False}


def test_pending_payment_is_never_resigned_and_never_executes():
    _fake_client("PENDING")
    from qedfy_agentkit import qedfy_action_provider
    out = json.loads(qedfy_action_provider().qedfy_preflight_check({"reserve": 100, "floor": 10, "scenarios": [[20]]}))
    assert out["safe_to_execute"] is False and out["payment_state"] == "pending"
    assert "same signature" in out["note"] and "never a new one" in out["note"]


def test_error_never_claims_no_charge():
    _fake_client("RAISE")
    from qedfy_agentkit import qedfy_action_provider
    out = json.loads(qedfy_action_provider().qedfy_preflight_check({"reserve": 100, "floor": 10, "scenarios": [[20]]}))
    assert out["safe_to_execute"] is False and "no charge" not in json.dumps(out)
    assert "cannot charge twice" in out["note"]


def test_requires_safe_qedfy_mcp():
    import pathlib, re
    t = pathlib.Path(__file__).resolve().parents[1].joinpath("pyproject.toml").read_text()
    assert re.search(r'"qedfy-mcp>=0\.1\.10"', t)


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("  ok ", name); n += 1
    print(f"ALL PASS: {n} ok")
