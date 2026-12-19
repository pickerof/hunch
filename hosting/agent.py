"""Entry point for the Agentverse managed runtime, which supplies agent."""

import hashlib
import os
import time
from datetime import datetime, timezone
from uuid import uuid4

from uagents import Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
    EndSessionContent,
    chat_protocol_spec,
)
import engine
import lab
import planner
import market
import sources

ROLE = "__ROLE__"
LIMIT = 0
chat = Protocol(spec=chat_protocol_spec)


def refresh(account):
    if account["state"] != "running":
        return
    raw = account["rule"]
    if "kind" in raw:
        r = planner.Plan.model_validate(raw)
        rows, _, signals, _, watch, _ = lab.dataset(r)
    else:
        r = engine.Rule.model_validate(raw)
        rows, feed = engine.history(r.market)
        watch = feed == "testnet"
    if not watch:
        account["note"] = "Waiting for a fresh feed."
        return
    for i, row in enumerate(rows):
        daily = "kind" in raw
        stamp = sources.settled(row[0], r.market) if daily else row[0] + engine.HOUR
        if stamp <= account["last"]:
            continue
        fill = (
            lab.advance(account, r, rows, i, signals)
            if daily
            else engine.advance(account, r, rows, i)
        )
        if fill:
            account["events"] = [fill] + account["events"][:9]
    account["note"] = (
        "Holding a simulated position."
        if account["position"]
        else "Entry pending at next close."
        if account["pending"]
        else "Watching for the next signal."
    )


def control(db, owner, cmd):
    a = db.get(owner)
    active = db.get("active") or []
    if cmd == "deploy":
        draft = db.get("draft" + owner)
        if not draft or time.time() - draft["created"] > 1800:
            return "Send a strategy to preview it first. Previews last 30 minutes."
        if a and a["state"] != "stopped":
            return "You already have a paper account. Send status or stop first."
        a = dict(
            rule=draft["rule"],
            state="running",
            last=int(time.time()),
            cash=1000.0,
            equity=1000.0,
            position=None,
            events=[],
            pending=False,
            note="Waiting for the next new close.",
        )
        db.set("draft" + owner, {})
    elif not a:
        return "No paper account yet. Send a rule to preview it."
    elif cmd in ("stop", "pause", "resume"):
        if a["state"] == "stopped":
            return "This account is stopped. Send a new rule to preview it."
        if cmd == "resume" and a["state"] != "paused":
            return "Account is already running."
        a.update(
            state={"stop": "stopped", "pause": "paused", "resume": "running"}[cmd],
            pending=False,
            last=int(time.time()),
            note="Waiting for a new close." if cmd == "resume" else "Balance frozen.",
        )
    elif a["state"] == "running":
        try:
            refresh(a)
        except Exception:
            a["note"] = "Price update unavailable. Showing last saved balance."
    db.set(owner, a)
    if a["state"] == "running" and owner not in active:
        db.set("active", active + [owner])
    elif a["state"] != "running" and owner in active:
        db.set("active", [x for x in active if x != owner])
    result = (
        f"PAPER · {a['state']} · ${a['cash']:.2f} cash · ${a['equity']:.2f} equity. "
        + a["note"]
    )
    if cmd == "activity":
        fills = [
            datetime.fromtimestamp(f["time"], timezone.utc).isoformat()
            + f" · {f['side']} at ${f['price']:.4f}"
            for f in a["events"][:5]
        ]
        result += "\n" + ("\n".join(fills) or "No fills yet.")
    return result


def preview(db, owner, r):
    if isinstance(r, planner.Plan):
        rows, source, _, _, watch, _ = lab.dataset(r)
        latest = rows[-1][1]
    else:
        rows, source = engine.history(r.market)
        latest = rows[-1][2]
        watch = source == "testnet"
    if not watch:
        return "Replay only. This trigger has no current feed. Try a BTC price rule."
    db.set(
        "draft" + owner, dict(rule=r.model_dump(mode="json"), created=int(time.time()))
    )
    return (
        f"PAPER PREVIEW\n{market.describe(r)}\n{r.market} last close ${latest:,.4f} ({source}). "
        f"First allocation ${10 * r.size:.2f} from $1,000 virtual cash. No orders placed. "
        "Reply deploy within 30 minutes to start tracking new closes. No real money."
    )


def answer(db, sender, q):
    owner = hashlib.sha256(sender.encode()).hexdigest()
    q = market.strip_mention(q, ROLE)
    cmd = q.lower().rstrip(".!")
    if cmd in ("", "hi", "hello", "help", "example"):
        return market.HOW[ROLE] + "\nTry “" + market.PROMPTS[ROLE][0] + "”"
    if cmd in ("status", "activity", "deploy", "pause", "resume", "stop"):
        if ROLE != "paper":
            return "Account commands belong to Hunch Paper. " + market.HOW[ROLE]
        return control(db, owner, cmd)
    if len(q) > 800:
        return "Please keep your idea under 800 characters."
    if ROLE == "paper":
        db.set("draft" + owner, {})
    if q[:5].upper() == "RULE ":
        try:
            r = market.parse(q)
        except (ValueError, TypeError):
            return "I couldn't read that rule. Send help for an example."
    else:
        m = "990191699" if "variational" in cmd or "yes" in cmd.split() else "BTC"
        r, _ = planner.plan(q, m, use_model=False)
        if isinstance(r, planner.Plan) and not any(
            q in p for p in market.PROMPTS.values()
        ):
            used = db.get("calls") or 0
            if used < LIMIT and os.getenv("ASI1_API_KEY"):
                db.set("calls", used + 1)
                r, _ = planner.plan(q, m, use_model=True, single_call=True)
    if isinstance(r, planner.Plan) and (
        r.kind == "question" or (r.kind == "dates" and not r.dates)
    ):
        return (
            "Evidence needed · "
            + (r.question or "Which verified dates define the event?")
            + " No returns estimated."
        )
    if ROLE == "research":
        return market.research(r)
    if ROLE == "backtest":
        return market.backtest(r)
    return preview(db, owner, r)


@chat.on_message(model=ChatMessage)
async def incoming(ctx: Context, sender: str, msg: ChatMessage):
    await ctx.send(
        sender,
        ChatAcknowledgement(
            timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id
        ),
    )
    q = "\n".join(c.text for c in msg.content if isinstance(c, TextContent)).strip()
    if not q or any(isinstance(c, EndSessionContent) for c in msg.content):
        return
    try:
        result = answer(ctx.storage, sender, q)
    except sources.Unavailable as exc:
        result = str(exc)
    except Exception as exc:
        ctx.logger.warning("Request failed " + str(type(exc)))
        result = "I couldn't process this request. Check the rule or try again. Send help for an example."
    await ctx.send(
        sender,
        ChatMessage(
            timestamp=datetime.now(timezone.utc),
            msg_id=uuid4(),
            content=[TextContent(text=market.display(result)), EndSessionContent()],
        ),
    )


@chat.on_message(model=ChatAcknowledgement)
async def ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
    pass


agent.include(chat)
if ROLE == "paper":

    @agent.on_interval(period=600.0)
    async def monitor(ctx: Context):
        active = ctx.storage.get("active") or []
        if active:
            i = (ctx.storage.get("cursor") or 0) % len(active)
            ctx.storage.set("cursor", i + 1)
            control(ctx.storage, active[i], "status")
