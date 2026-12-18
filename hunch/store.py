"""Private local workspace. Each paper agent gets its own virtual $1,000."""

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from uuid import uuid4

from . import lab, planner, sources
from .engine import HOUR, ROOT, START, Rule, advance, history

DB = (
    ROOT
    / ".runtime"
    / ("ui-test.sqlite" if os.getenv("HUNCH_UI_TEST") == "1" else "hunch.sqlite")
)
OWNER = "local"
VISITOR_LIMIT = 50


@contextmanager
def db():
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=10)
    try:
        with conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS items (id TEXT PRIMARY KEY, owner TEXT, kind TEXT, body TEXT)"
            )
            conn.execute("BEGIN IMMEDIATE")
            yield conn
    finally:
        conn.close()


def items(conn, owner, kind):
    return [
        json.loads(row[0])
        for row in conn.execute(
            "SELECT body FROM items WHERE owner=? AND kind=? ORDER BY rowid DESC",
            (owner, kind),
        )
    ]


def save(conn, owner, kind, body):
    conn.execute(
        "INSERT OR REPLACE INTO items VALUES (?,?,?,?)",
        (body["id"], owner, kind, json.dumps(body, allow_nan=False)),
    )
    return body


def record(owner, kind, rule, **extra):
    with db() as conn:
        return save(
            conn,
            owner,
            kind,
            dict(
                id=uuid4().hex,
                created=int(time.time()),
                rule=rule.model_dump(mode="json"),
                **extra,
            ),
        )


def deploy(owner, rule):
    now = int(time.time())
    with db() as conn:
        for agent in items(conn, owner, "agents"):
            if agent["state"] != "stopped" and agent["rule"] == rule.model_dump(
                mode="json"
            ):
                return agent
        return save(
            conn,
            owner,
            "agents",
            dict(
                id=uuid4().hex,
                rule=rule.model_dump(mode="json"),
                created=now,
                state="running",
                last=now,
                cash=START,
                equity=START,
                position=None,
                events=[],
                note="Waiting for the next daily close"
                if isinstance(rule, planner.Plan)
                else "Waiting for the next completed hour",
                pending=False,
            ),
        )


def change(owner, uid, action):
    with db() as conn:
        agent = next((a for a in items(conn, owner, "agents") if a["id"] == uid), None)
        if not agent:
            raise ValueError("Unknown agent")
        if agent["state"] == "stopped":
            raise ValueError(
                "A stopped agent is archived. Deploy the rule again to restart."
            )
        if action not in ("pause", "resume", "stop"):
            raise ValueError("Unknown action")
        agent["state"] = {"pause": "paused", "resume": "running", "stop": "stopped"}[
            action
        ]
        agent["pending"] = False
        agent["note"] = {
            "pause": "Paused · paper balance frozen",
            "resume": "Waiting for a new close",
            "stop": "Stopped · final paper value frozen",
        }[action]
        agent["last"] = int(time.time())
        return save(conn, owner, "agents", agent)


def tick(a, bars, source, now):
    if a["state"] != "running":
        return
    rule = Rule.model_validate(a["rule"])
    t, _, price = bars[-1]
    close = t + HOUR
    if source != "testnet" or not 0 <= now - close < HOUR:
        a["note"] = "Waiting for fresh 1024EX prices"
        return
    if close <= a["last"]:
        return
    event = advance(a, rule, bars, len(bars) - 1)
    if event:
        a["events"].insert(0, event)
    a["note"] = (
        "Holding until timed exit"
        if a["position"]
        else "Signal detected · paper buy at next hourly close"
        if a["pending"]
        else "Watching for a signal"
    )


def poll():
    with db() as conn:
        pending = conn.execute(
            "SELECT id,body FROM items WHERE kind='agents'"
        ).fetchall()
    for uid, body in pending:
        old = json.loads(body)
        if old["state"] != "running":
            continue
        daily = "kind" in old["rule"]
        if daily:
            rule = planner.Plan.model_validate(old["rule"])
            try:
                data = lab.dataset(rule)
            except sources.Unavailable:
                continue
        else:
            bars, source = history(old["rule"]["market"])
        with db() as conn:
            row = conn.execute(
                "SELECT owner,body FROM items WHERE id=?", (uid,)
            ).fetchone()
            if row:
                current = json.loads(row[1])
                if current["state"] != "running":
                    continue
                if daily:
                    lab.tick(current, rule, data)
                else:
                    tick(current, bars, source, int(time.time()))
                if current != json.loads(row[1]):
                    save(conn, row[0], "agents", current)


def allow_visitor_call():
    """Reserve one of the remaining local model requests, total across restarts of the optional public service."""
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS visitor_calls (stamp INTEGER)")
        if conn.execute("SELECT COUNT(*) FROM visitor_calls").fetchone()[0] >= VISITOR_LIMIT:
            return False
        conn.execute("INSERT INTO visitor_calls VALUES (?)", (int(time.time()),))
        return True
