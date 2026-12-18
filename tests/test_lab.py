from datetime import date

import pytest
from fastapi.testclient import TestClient

from hunch import lab, planner, sources, store
from hunch.api import app
from hunch.planner import Plan


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    monkeypatch.setenv("HUNCH_OFFLINE", "1")
    monkeypatch.setattr(sources, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(sources, "_cache", {})
    monkeypatch.setattr(store, "DB", tmp_path / "test.db")


def rows(*values):
    return [(f"2025-01-{i + 1:02}", v) for i, v in enumerate(values)]


def test_original_hunch_and_no_early_fill():
    r, _ = planner.plan("I think that btc will rise if the next fed rates fall", "BTC")
    result = lab.simulate(r)
    assert r.kind == "fed_cut" and r.market == "BTC"
    assert result["matches"] == 11
    assert result["insight"]["count"] == 11
    assert "Too few" in result["insight"]["verdict"]
    assert not result["insight"]["watch"]
    for t in result["trades"]:
        assert t["entry"] == sources.settled(t["signal"], "BTC") + 86400
        assert t["exit"] == t["entry"] + 5 * 86400
    assert result["insight"]["examples"][0]["url"].endswith("monetary20251210a.htm")


def test_price_reversal_and_daily_paper(monkeypatch):
    r, _ = planner.plan("I see that Apple always goes up and then it goes down", "BTC")
    assert (r.market, r.kind, r.side) == ("AAPL", "move", "short")
    series = rows(100, 110, 111, 100, 99)
    monkeypatch.setattr(sources, "prices", lambda m: (series, "daily"))
    result = lab.simulate(r)
    assert len(result["trades"]) == 1
    trade = result["trades"][0]
    assert (trade["buy"], trade["sell"]) == (111, 100)
    assert trade["pnl"] == pytest.approx(100 * ((11 / 111) - 0.001 * (1 + 100 / 111)))
    a = store.deploy("local", r)
    a["last"] = 0
    for i in range(1, len(series) + 1):
        partial = series[:i]
        events, links, watch, note = lab.signals(r, partial)
        for _ in range(2):
            lab.tick(a, r, (partial, "daily", events, links, watch, note))
        assert a["equity"] == pytest.approx(result["curve"][i - 1]["value"])
    assert len(a["events"]) == 2


def test_greeting_requires_evidence(monkeypatch):
    r, _ = planner.plan('every time Trump says "hi" BTC makes money', "BTC")
    assert r.kind == "dates" and r.phrase == "hi"
    assert "needs" in lab.review(r, "test")
    monkeypatch.setattr(
        sources,
        "posts",
        lambda: [("d", v, "url") for v in ["hi…", "hi-ranking", "high", "Hi!"]],
    )
    assert [a[1] for a in sources.hits("hi")] == ["Hi!"]


def test_sketch_matches_only_the_past():
    r, _ = planner.plan("Does it keep climbing?", "AAPL", pattern=[1, 0, 1])
    r.window = 5
    s = rows(100, 90, 80, 90, 100, 400, 20)
    assert not lab.signals(r, s[:4])[0]
    assert 4 in lab.signals(r, s)[0]
    assert 4 in lab.signals(r, s[:5])[0]
    assert not lab.shape([1, 1, 1], [1, 0, 1])


def test_custom_dates_and_replay_only():
    headers = {"X-Hunch": "studio"}
    with TestClient(app) as c:
        data = c.post(
            "/api/research",
            headers=headers,
            json={
                "idea": "The thing happened",
                "market": "BTC",
                "dates": ["2024-09-18", "2024-09-18", "2024-11-07"],
            },
        ).json()
        assert data["matches"] == 2
        result = c.post(
            "/api/backtest", headers=headers, json={"rule": data["rule"], "save": True}
        ).json()
        assert len(result["trades"]) == 2
        assert not result["insight"]["watch"]
        assert (
            c.post("/api/agents", headers=headers, json=data["rule"]).status_code == 422
        )
        assert c.get("/api/state").json()["runs"][0]["rule"]["dates"] == [
            "2024-09-18",
            "2024-11-07",
        ]


def test_cross_market_cannot_see_a_later_close(monkeypatch):
    monkeypatch.setattr(sources, "prices", lambda _: (rows(100, 105, 100), "daily"))
    r = Plan(name="cross", kind="move", market="AAPL", driver="BTC")
    signals, *_ = lab.signals(r, rows(11, 12, 13))
    assert set(signals) == {2}


def test_headline_requires_all_terms_and_publication_before_close(monkeypatch):
    def news(_):
        return [
            dict(
                text=text,
                url="https://news.google.com/",
                day="2025-01-02",
                stamp=sources.settled("2025-01-02", "AAPL") + 1,
            )
            for text in ["Apple iPhone", "Apple opens stores", "Apple announces iPhone"]
        ]

    monkeypatch.setattr(sources, "headlines", news)
    r = Plan(name="mentions", kind="headlines", market="AAPL", query="Apple iPhone")
    signals, _, watch, _ = lab.signals(r, rows(100, 102, 104))
    assert watch and set(signals) == {2}
    r.query = "Apple iPad"
    assert not lab.signals(r, rows(100, 102, 104))[0]


def test_no_fake_signals_or_division_by_zero():
    r = Plan(name="unavailable", market="BTC", kind="dates", dates=[date(2001, 1, 1)])
    result = lab.simulate(r)
    assert result["matches"] == 0
    assert result["insight"]["average"] is None and result["pnl"] == 0


def test_model_cannot_supply_dates_or_switch_speaker(monkeypatch):
    monkeypatch.delenv("HUNCH_OFFLINE")
    monkeypatch.setenv("ASI1_API_KEY", "test")

    class Stub:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"market":"DOGE","kind":"posts","name":"Elon","dates":["2020-01-01"]}'
                        }
                    }
                ]
            }

    monkeypatch.setattr(planner.httpx, "post", lambda *a, **kw: Stub())
    r, _ = planner.plan("Does DOGE go up when Elon tweets?", "BTC")
    assert r.kind == "dates" and r.dates == []
