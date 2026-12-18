import pytest
from fastapi.testclient import TestClient

from hunch import engine, store
from hunch.api import app


@pytest.fixture
def rule():
    return engine.Rule(
        market="BTC",
        name="test",
        direction="drop",
        threshold=1,
        window=1,
        hold=2,
        size=20,
    )


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("HUNCH_OFFLINE", "1")
    monkeypatch.setattr(store, "DB", tmp_path / "test.db")
    monkeypatch.setattr(engine, "_cache", {})


def series(prices):
    return [[i * 3600, 999, price] for i, price in enumerate(prices)]


def test_trade_clock_and_costs(rule):
    bars = series([100, 98, 90, 80, 99])
    r = engine.replay(rule, bars)
    assert r["trades"][0]["entry"] == 10800
    assert r["trades"][0]["exit"] == 18000
    assert r["trades"][0]["buy"] == 90
    assert r["end"] == pytest.approx(800 + 200 / 1.001 / 90 * 99 * 0.999)
    assert r["drawdown"] > 2
    assert r["win"] == 100
    assert r["curve"][:3] == engine.replay(rule, bars[:3])["curve"]


def test_event_units_and_gap(rule):
    rule.market = "990191699"
    rule.threshold = 2
    bars = series([0.16, 0.14, 0.20, 0.14, 0.20])
    assert engine.move(rule, bars, 1) == pytest.approx(-2)
    del bars[2]
    r = engine.replay(rule, bars)
    assert r["skipped"] == 1 and not r["trades"] and not r["open"]


def test_paper_pause_and_replay_agree(rule):
    bars = series([100, 98, 90, 80, 99, 98, 100])
    a = store.deploy("alice", rule)
    a["last"] = 0
    for i in range(len(bars)):
        current = bars[: i + 1]
        close = current[-1][0] + 3600
        store.tick(a, current, "snapshot", close)
        assert a["last"] < close
        store.tick(a, current, "testnet", close)
        store.tick(a, current, "testnet", close)
        assert a["equity"] == pytest.approx(engine.replay(rule, current)["end"])
    assert len(a["events"]) == 3
    assert store.deploy("alice", rule)["id"] == a["id"]
    with pytest.raises(ValueError):
        store.change("other", a["id"], "stop")
    frozen = store.change("alice", a["id"], "stop")
    store.tick(frozen, bars, "testnet", bars[-1][0] + 3600)
    assert frozen["state"] == "stopped"
    with pytest.raises(ValueError):
        store.change("alice", a["id"], "resume")


def test_filter_open_bars():
    rows = [
        dict(
            openTime=b[0] * 1000, closeTime=(b[0] + 3600) * 1000, open=b[1], close=b[2]
        )
        for b in series([1, 2, 3, 4])
    ]
    assert len(engine.parse_bars({"data": rows}, "BTC", 11000)) == 3


def test_http_workflow(rule):
    headers = {"x-hunch": "studio"}
    with TestClient(app) as c:
        assert len(c.get("/api/markets").json()) == 5
        assert c.post("/api/agents", json=rule.model_dump()).status_code == 403
        assert (
            c.post(
                "/api/agents", headers=headers, json={**rule.model_dump(), "size": 200}
            ).status_code
            == 422
        )
        res = c.post(
            "/api/research",
            json={
                "idea": "Buy YES after a 2¢ drop in 1h, sell after 4h.",
                "market": "990191699",
            },
            headers=headers,
        ).json()
        assert res["rule"]["threshold"] == 2
        r = c.post(
            "/api/backtest",
            json={"rule": res["rule"], "period": "late", "save": True},
            headers=headers,
        ).json()
        assert 100 < len(r["curve"]) < 250
        assert c.post(
            "/api/listings", headers=headers, json={"rule": res["rule"], "credits": 5}
        ).is_success
        state = c.get("/api/state").json()
        assert len(state["listings"]) == len(state["runs"]) == 1
        assert "API_KEY" not in str(state)


def test_visitor_ceiling():
    assert all(store.allow_visitor_call() for _ in range(50))
    assert not store.allow_visitor_call()
