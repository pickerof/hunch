"""Independent public chat services. Private studio orchestration lives in agents.py."""

import asyncio
import hashlib
import json
import re
import time
from collections import deque

from . import engine, lab, planner, sources, store

HOSTED = json.loads((engine.ROOT / "hosting/addresses.json").read_text())
EXAMPLE = "Buy BTC after a 1% drop in 2h, sell after 6h."
PROMPTS = {
    "research": [
        "Does Bitcoin usually rise after a Fed rate cut?",
        "Apple goes up and then goes down.",
        EXAMPLE,
    ],
    "backtest": [
        EXAMPLE,
        "Test Bitcoin after Fed rate cuts.",
        "Buy ETH after a 1.5% rise in 4h, sell after 12h.",
    ],
    "paper": [EXAMPLE, "status", "activity"],
}
ABOUT = {
    "research": "Turn a rough trading idea into a falsifiable test. Check data availability, historical signal counts, assumptions and a competing explanation. Export the rule.",
    "backtest": "Replay a strategy on $1,000 of simulated capital. Compare early and recent performance, trade count, fees and drawdown. No account or orders.",
    "paper": "Run a persistent $1,000 practice account on fresh prices. Preview a rule, start it explicitly, inspect simulated fills and pause, resume or stop.",
}
HOW = {
    "research": "Send a hunch about a US stock, crypto, Fed decision or price pattern. Get a data source and signal count or a concrete question if evidence is missing. Copy the RULE line into Hunch Backtest or Hunch Paper to reuse the same assumptions.",
    "backtest": "Send a strategy or paste a RULE line from Hunch Research. You get a historical replay plus separate first 80% and final 20% tests. Each starts flat with $1,000. Daily prices come from Yahoo Finance, hourly examples from 1024EX testnet. Sample splits do not guarantee performance.",
    "paper": "Send a strategy or paste a RULE line. Review the preview. Reply deploy within 30 minutes to start watching new closes. Use status, activity, pause, resume or stop from the same sender. Each sender gets one running account. Archived sources cannot trigger forward trades.",
}
PER_MINUTE = deque()


def card(r):
    data = r.model_dump(
        mode="json",
        exclude={"thesis", "query", "question", "risk"},
        exclude_defaults=True,
    )
    return "RULE " + json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def parse(text):
    if len(text) > 800:
        raise ValueError
    data = json.loads(text[5:])
    if not isinstance(data, dict):
        raise ValueError
    r = (
        planner.Plan.model_validate(data)
        if "kind" in data
        else engine.Rule.model_validate(data)
    )
    if isinstance(r, planner.Plan) and r.kind in ("headlines", "question"):
        raise ValueError
    return r


def describe(r):
    return lab.describe(r) if isinstance(r, planner.Plan) else engine.describe(r)


def research(r):
    if isinstance(r, planner.Plan):
        rows, source, signals, links, _, note = lab.dataset(r)
        matches = len(signals)
        span = f"{rows[0][0]} to {rows[-1][0]}"
        risk = (
            r.risk
            or "Compare with ordinary entry dates to check whether the broader market explains the move."
        )
        evidence = " · ".join(l["url"] for l in links)
    else:
        rows, source = engine.history(r.market)
        matches = engine.research(r, rows)["matches"]
        span = f"{len(rows)} hourly closes"
        note = "1024EX testnet or saved sample."
        risk = "Overlapping price moves can describe the same rally or selloff."
        evidence = engine.path(r.market)
    return (
        f"TEST PLAN\n{describe(r)}\nEvidence · {matches} signal dates or hours across {span} ({source}). "
        f"Signals may overlap. {note}\nWhat could fool us? {risk}\n{evidence}\n"
        f"Copy this line into Hunch Backtest or Hunch Paper.\n{card(r)}"
    )


def backtest(r):
    if isinstance(r, planner.Plan):
        runs = [lab.simulate(r, p) for p in ("all", "early", "late")]
        source = "Yahoo Finance · " + runs[0]["source"]
        note = runs[0]["insight"]["verdict"]
    else:
        rows, src = engine.history(r.market)
        cut = int(len(rows) * 0.8)
        if min(cut, len(rows) - cut) < 3:
            return "Too few bars to split this sample."
        runs = [engine.replay(r, series) for series in (rows, rows[:cut], rows[cut:])]
        source = "1024EX · " + src
        note = "Overlapping signals are skipped while holding."
    lines = [
        "HISTORICAL REPLAY",
        describe(r),
        source + " · $1,000 per sample · assumed 0.1% each side",
    ]
    for label, s in zip(("All", "First 80%", "Final 20%"), runs):
        win = "n/a" if s["win"] is None else f"{s['win']:.1f}%"
        lines.append(
            f"{label} · ${s['end']:.2f} · {len(s['trades'])} closed trades · {win} wins · {s['drawdown']:.2f}% max drawdown"
        )
    lines.extend(
        [
            note,
            "Simulation only. Copy this line to Hunch Paper for a forward preview.",
            card(r),
        ]
    )
    return "\n".join(lines)


def paper_preview(owner, r):
    if isinstance(r, planner.Plan):
        rows, source, _, _, watch, _ = lab.dataset(r)
        latest = rows[-1][1]
    else:
        rows, source = engine.history(r.market)
        latest = rows[-1][2]
        watch = source == "testnet"
    if not watch:
        return "Replay only. This trigger has no current feed. Try a BTC price rule."
    with store.db() as conn:
        store.save(
            conn,
            owner,
            "draft",
            dict(
                id="draft-" + owner,
                created=int(time.time()),
                rule=r.model_dump(mode="json"),
            ),
        )
    return (
        f"PAPER PREVIEW\n{describe(r)}\n{r.market} last close ${latest:,.4f} ({source}). "
        f"First allocation ${r.dollars or 10 * r.size:.2f} from $1,000 virtual cash. No orders placed. "
        "Reply deploy within 30 minutes to start tracking new closes. No wallet or real money."
    )


def activity(owner):
    with store.db() as conn:
        accounts = store.items(conn, owner, "agents")
    if not accounts:
        return "No paper account yet. Send a rule to preview it."
    a = accounts[0]
    fills = [
        time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(x["time"]))
        + f" · {x['side']} at ${x['price']:.4f}"
        for x in a["events"][:5]
    ]
    return (
        f"{a['state']} · ${a['cash']:.2f} cash · ${a['equity']:.2f} paper equity\n"
        + ("\n".join(fills) or "No fills yet. " + a["note"])
    )


MENTION_RE = re.compile(r"^@([\w.-]+)(?:[,:]|\s|$)\s*")


def strip_mention(text, role):
    """ASI:One prefixes a chat with our address or handle. Keep other mentions intact."""
    text = text.strip()
    match = MENTION_RE.match(text)
    if match and match[1].lower() in (f"hunch-{role}", HOSTED[role]):
        return text[match.end() :]
    return text


async def reply(role, sender, text, control):
    owner = hashlib.sha256(("market:" + sender).encode()).hexdigest()
    q = strip_mention(text, role)
    cmd = q.lower().rstrip(".!")
    if cmd in ("", "hi", "hello", "help", "example"):
        return HOW[role] + "\nTry “" + PROMPTS[role][0] + "”"
    if cmd in ("deploy", "pause", "resume", "stop", "status", "activity"):
        if role != "paper":
            return "Account commands belong to Hunch Paper. " + HOW[role]
        try:
            if cmd == "activity":
                return activity(owner)
            result = control(owner, cmd)
            if cmd == "deploy" and " · running · " in result:
                with store.db() as conn:
                    conn.execute(
                        "DELETE FROM items WHERE owner=? AND kind='draft'", (owner,)
                    )
            return result
        except ValueError as exc:
            return str(exc)
    if len(q) > 800:
        return "Please keep your idea under 800 characters."
    now = time.monotonic()
    while PER_MINUTE and now - PER_MINUTE[0] > 60:
        PER_MINUTE.popleft()
    if len(PER_MINUTE) >= 24:
        return "The demo is busy. Try again in a minute."
    PER_MINUTE.append(now)
    if role == "paper":
        with store.db() as conn:
            conn.execute("DELETE FROM items WHERE owner=? AND kind='draft'", (owner,))
    try:
        if q[:5].upper() == "RULE ":
            r = parse(q)
        else:
            m = "990191699" if "variational" in cmd or "yes" in cmd.split() else "BTC"
            # Exact starter prompts and exported rules work without model credits.
            r, _ = await asyncio.to_thread(planner.plan, q, m, use_model=False)
            if (
                isinstance(r, planner.Plan)
                and (
                    r.kind in ("question", "dates")
                    or not any(q in examples for examples in PROMPTS.values())
                )
                and store.allow_visitor_call()
            ):
                r, _ = await asyncio.to_thread(
                    planner.plan, q, m, use_model=True, single_call=True
                )
        if isinstance(r, planner.Plan) and (
            r.kind == "question" or (r.kind == "dates" and not r.dates)
        ):
            return f"Evidence needed · {r.question or 'Which verified dates define the event?'} No returns estimated. Try “{PROMPTS[role][0]}”"
        if role == "research":
            return await asyncio.to_thread(research, r)
        if role == "backtest":
            return await asyncio.to_thread(backtest, r)
        return await asyncio.to_thread(paper_preview, owner, r)
    except sources.Unavailable as exc:
        return str(exc)
    except (ValueError, TypeError):
        return "I couldn't read that rule. Send help for an example."


def display(answer):
    """Agentverse renders paired dollar signs as math and joins single newlines."""
    return "\n\n".join(
        line if line.startswith("RULE ") else line.replace("$", "USD ")
        for line in answer.splitlines()
    )
