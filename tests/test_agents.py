import asyncio

from hunch import agents, store
from hunch.private import LocalTeam


def test_chat_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setenv("HUNCH_OFFLINE", "1")
    monkeypatch.setattr(store, "DB", tmp_path / "db")
    monkeypatch.setattr(agents.engine, "ROOT", tmp_path)
    rows = [[3600 * i, 100, 100 if i % 2 else 98] for i in range(30)]
    monkeypatch.setattr(agents.engine, "fixture", lambda m: rows)
    monkeypatch.setattr(agents.engine, "_cache", {})

    def fail(*args, **kwargs):
        raise AssertionError("Private chat must not register agents")

    monkeypatch.setattr(agents.Agent, "start_registration_loop", fail)
    monkeypatch.setattr(agents, "register_agent", fail)

    async def scenario():
        local = LocalTeam()
        try:
            assert len({x.address for x in local.team.values()}) == 3
            assert all(x.mailbox_client is None for x in local.team.values())
            assert "closed trades" in await local.send(agents.EXAMPLE)
            assert "running" in await local.send("deploy")
            assert "already exists" in await local.send("deploy")
            assert "paused" in await local.send("pause")
            assert "running" in await local.send("resume")
            assert "stopped" in await local.send("stop")
        finally:
            await local.close()

    asyncio.run(asyncio.wait_for(scenario(), 15))


def test_private_chat_http(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from hunch.api import app

    monkeypatch.setenv("HUNCH_OFFLINE", "1")
    monkeypatch.setattr(store, "DB", tmp_path / "db")
    monkeypatch.setattr(agents.engine, "ROOT", tmp_path)
    monkeypatch.setattr(agents.engine, "_cache", {})
    rows = [[3600 * i, 100, 100 if i % 2 else 98] for i in range(30)]
    monkeypatch.setattr(agents.engine, "fixture", lambda m: rows)
    with TestClient(app) as client:
        for message, expected in [
            ("help", "Try"),
            (agents.EXAMPLE, "closed trades"),
            ("deploy", "running"),
            ("stop", "stopped"),
        ]:
            response = client.post(
                "/api/chat", headers={"x-hunch": "studio"}, json={"text": message}
            )
            assert response.status_code == 200
            assert expected in response.json()["reply"]
    assert not hasattr(app.state, "team")
