import asyncio

from hunch import agents, engine, market, store


def test_independent_roles_and_rule_handoff(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", tmp_path / "demo.sqlite")
    monkeypatch.setenv("HUNCH_OFFLINE", "1")
    monkeypatch.setattr(engine, "history", lambda m: (engine.fixture(m), "testnet"))

    def ask(role, text, sender="builder"):
        return asyncio.run(agents.respond(role, sender, text, None, public=True))

    research = ask("research", market.EXAMPLE)
    assert "TEST PLAN" in research and "closed trades" not in research
    rule = research.splitlines()[-1]
    assert rule.startswith("RULE ")
    backtest = ask("backtest", rule)
    assert "Final 20%" in backtest and "max drawdown" in backtest
    assert backtest.splitlines()[-1] == rule
    assert "Account commands belong" in ask("backtest", "deploy")
    assert "PAPER PREVIEW" in ask("paper", rule)
    assert "No paper agent" in ask("paper", "status")
    assert "running" in ask("paper", "deploy")
    assert "No paper account" in ask("paper", "activity", "other")
    assert "paper equity" in ask("paper", "activity")
    assert "paused" in ask("paper", "pause")
    assert "running" in ask("paper", "resume")
    assert "stopped" in ask("paper", "stop")
    assert "Send a strategy first" in ask("paper", "deploy")
    assert "TEST PLAN" in ask("research", market.PROMPTS["research"][0])
    assert "HISTORICAL REPLAY" in ask("backtest", market.PROMPTS["backtest"][1])
    assert "couldn't read" in ask("paper", 'RULE {"market":"BTC","kind":"headlines"}')


def test_display_keeps_cards_and_does_not_trigger_math():
    message = 'All · $964.30\nLate · $952.10\nRULE {"name":"$BTC"}'
    assert (
        market.display(message)
        == 'All · USD 964.30\n\nLate · USD 952.10\n\nRULE {"name":"$BTC"}'
    )


def test_strip_leading_asi1_agent_mentions(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", tmp_path / "demo.sqlite")
    monkeypatch.setenv("HUNCH_OFFLINE", "1")
    monkeypatch.setattr(engine, "history", lambda m: (engine.fixture(m), "testnet"))

    def ask(role, text, sender="builder"):
        return asyncio.run(agents.respond(role, sender, text, None, public=True))

    rule = ask("research", market.EXAMPLE).splitlines()[-1]
    assert "HISTORICAL REPLAY" in ask("backtest", f"@hunch-backtest {rule}")
    assert "PAPER PREVIEW" in ask("paper", f"@hunch-paper {rule}")
    assert "running" in ask("paper", "@hunch-paper deploy")
    assert "couldn't read" in ask("backtest", "@hunch-backtest RULE {invalid}")
