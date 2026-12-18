"""Three uAgents. Default invocation prints local addresses without publishing."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import secrets
import time
from collections import deque

from pydantic import TypeAdapter
from uagents import Agent, Bureau, Context, Model, Protocol
from uagents.registration import BatchAlmanacApiRegistrationPolicy
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
    chat_protocol_spec,
)
from uagents_core.utils.registration import (
    AgentverseRegistrationRequest,
    RegistrationRequestCredentials,
    register_agent,
)

from . import engine, lab, planner, store
from . import market as services

RULE = TypeAdapter(engine.Rule | planner.Plan)

ROLES = services.ABOUT
EXAMPLE = "Buy BTC after a 1% drop in 2h, sell after 6h."
BADGES = "![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)\n![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)"
BUDGET = deque()
HOSTED = json.loads((engine.ROOT / "hosting/addresses.json").read_text())


def cloud_url(role):
    return "https://agentverse.ai/agents/details/" + HOSTED[role]


class Simulate(Model):
    rule: str


class Control(Model):
    owner: str
    command: str


class Report(Model):
    text: str


def summary(rule):
    if isinstance(rule, planner.Plan):
        result = lab.simulate(rule)
        stats = result["insight"]
        return f"{result['summary']} {stats['count']} closed trades. $1,000 → ${result['end']:.2f} paper value. {stats['verdict']} {rule.risk}"
    bars, source = engine.history(rule.market)
    r = engine.replay(rule, bars)
    win = f"{r['win']:.1f}%" if r["win"] is not None else "n/a"
    return (
        f"{engine.describe(rule)}\n1024EX {source} · {len(bars)} hourly observations · "
        f"{r['matches']} signals · {len(r['trades'])} closed trades. "
        f"$1,000 paper start → ${r['end']:.2f}. Win rate {win}, max drawdown {r['drawdown']:.2f}%. "
        "Estimated 0.1% each side. Historical simulation only."
    )


def control(owner, command):
    with store.db() as conn:
        drafts = store.items(conn, owner, "draft")
        agents = store.items(conn, owner, "agents")
    if command == "deploy":
        if not drafts or time.time() - drafts[0]["created"] > 1800:
            return "Send a strategy first. A pending test expires in 30 minutes."
        if agents and agents[0]["state"] != "stopped":
            return "A paper strategy already exists. Use status, pause, resume or stop first."
        rule = RULE.validate_python(drafts[0]["rule"])
        agent = store.deploy(owner, rule)
    elif not agents:
        return "No paper agent yet. Send an idea, then type deploy."
    elif command == "status":
        agent = agents[0]
    else:
        agent = store.change(owner, agents[0]["id"], command)
    return (
        f"{agent['rule']['name']} · {agent['state']} · ${agent['equity']:.2f} paper value. "
        f"{agent['note']}. {len(agent['events'])} simulated orders. Commands: status, pause, resume, stop."
    )


async def respond(role, sender, text, ask, public=False):
    if public:
        return await services.reply(role, sender, text, control)
    owner = hashlib.sha256(sender.encode()).hexdigest()
    command = text.strip().lower().rstrip(".!")
    if command in ("status", "pause", "resume", "stop", "deploy"):
        if role == "paper":
            return control(owner, command)
        return await ask("paper", Control(owner=owner, command=command))
    if command in ("", "help", "hi", "hello"):
        return f"{ROLES[role]} Try “{EXAMPLE}” or specify Variational YES in cents. After the test, type deploy to start a $1,000 paper account. No real orders."
    if len(text) > 800:
        return "Please shorten the idea to 800 characters."
    now = time.monotonic()
    while BUDGET and now - BUDGET[0] > 60:
        BUDGET.popleft()
    if len(BUDGET) >= 10:
        return "The research desk is busy. Try again in a minute."
    BUDGET.append(now)
    # A failed revision must never leave an earlier rule armed for deployment.
    with store.db() as conn:
        conn.execute("DELETE FROM items WHERE owner=? AND kind='draft'", (owner,))
    market = (
        "990191699" if "variational" in command or "yes" in command.split() else "BTC"
    )
    rule, provider = await asyncio.to_thread(
        planner.plan,
        text,
        market,
        use_model=True,
    )
    if rule is None:
        return provider
    if isinstance(rule, planner.Plan):
        if rule.kind in ("dates", "question"):
            return f"{rule.thesis} {rule.question} Open the studio to review dated evidence before testing. No paper order."
        review = await asyncio.to_thread(lab.review, rule, provider)
        if review.get("needs"):
            return review["needs"]
        if not review["insight"]["watch"]:
            return await asyncio.to_thread(summary, rule)
    if role == "backtest":
        report = await asyncio.to_thread(summary, rule)
    else:
        report = await ask("backtest", Simulate(rule=rule.model_dump_json()))
    with store.db() as conn:
        store.save(
            conn,
            owner,
            "draft",
            dict(
                id="draft-" + owner,
                created=int(time.time()),
                rule=rule.model_dump(mode="json"),
            ),
        )
    return f"{provider} · {report}\nReply deploy to run this rule on new closes with paper money, or send a revised rule."


def readme(role):
    prompts = "\n".join("- " + x for x in services.PROMPTS[role])
    return f"""**[Open Hunch {role.title()} on Agentverse Cloud]({cloud_url(role)})**

This original mailbox depends on a local host. Use the cloud link above for ongoing access. Start and manage paper accounts on the same profile.

{BADGES}

# Hunch {role.title()}

{ROLES[role]}

## Try it in ASI:One

{services.HOW[role]}

{prompts}

## Access

Send a plain text message via the Fetch.ai Chat Protocol. Demo service runs during the hackathon while the host is online. Shared AI quota with local fallback. Use public market ideas only. Requests may be processed by ASI:One. Paper records are stored by sender. No wallets, trading keys or personal data needed. Simulation only. Historical performance does not predict future returns."""


def seed_for(role):
    path = engine.ROOT / ".runtime" / (role + ".seed")
    path.parent.mkdir(exist_ok=True, mode=0o700)
    if not path.exists():
        with open(
            path, "x", opener=lambda path, flags: os.open(path, flags, 0o600)
        ) as f:
            f.write(secrets.token_hex(32))
    return path.read_text().strip()


def build(public=False):
    agents = {}
    for i, role in enumerate(ROLES):
        file = engine.ROOT / ".runtime" / (role + ".md")
        seed = seed_for(role)
        file.write_text(readme(role))
        agents[role] = Agent(
            name="Hunch " + role.title() + " (mailbox)",
            seed=seed,
            mailbox=public,
            port=8420 + i,
            host="127.0.0.1",
            network="testnet",
            enable_agent_inspector=False,
            report_events=False,
            description=ROLES[role],
            readme_path=str(file),
            log_level=logging.WARNING,
        )
    peers = {a.address for a in agents.values()}

    @agents["backtest"].on_message(model=Simulate, replies=Report)
    async def run_test(ctx: Context, sender: str, msg: Simulate):
        if sender in peers:
            result = await asyncio.to_thread(summary, RULE.validate_json(msg.rule))
            await ctx.send(sender, Report(text=result))

    @agents["paper"].on_message(model=Control, replies=Report)
    async def manage(ctx: Context, sender: str, msg: Control):
        if sender in peers:
            try:
                reply = control(msg.owner, msg.command)
            except ValueError as err:
                reply = str(err)
            await ctx.send(sender, Report(text=reply))

    @agents["paper"].on_interval(period=60)
    async def watch(ctx: Context):
        await asyncio.to_thread(store.poll)

    def attach(role):
        chat = Protocol(spec=chat_protocol_spec)

        @chat.on_message(model=ChatMessage)
        async def incoming(ctx: Context, sender: str, msg: ChatMessage):
            await ctx.send(sender, ChatAcknowledgement(acknowledged_msg_id=msg.msg_id))
            if not msg.text().strip() or sender in peers:
                return

            async def ask(dest, request):
                reply, _ = await ctx.send_and_receive(
                    agents[dest].address, request, Report, timeout=16
                )
                if not isinstance(reply, Report):
                    raise TimeoutError
                return reply.text

            try:
                answer = await respond(role, sender, msg.text(), ask, public)
                if public:
                    answer = services.display(answer)
            except Exception:
                answer = "Could not complete that request. Check status before retrying. Send help for an example."
            await ctx.send(
                sender,
                ChatMessage(content=[TextContent(text=answer), EndSessionContent()]),
            )

        @chat.on_message(model=ChatAcknowledgement)
        async def ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
            pass

        agents[role].include(chat)

    for role in agents:
        attach(role)
    return agents


def publish(agents):
    key = os.environ["AGENTVERSE_API_KEY"]
    for role, agent in agents.items():
        cfg = agent.agentverse
        req = AgentverseRegistrationRequest(
            name=agent.name,
            endpoint=cfg.mailbox_endpoint,
            protocols=agent.info.protocols,
            type="mailbox",
            description=ROLES[role],
            readme=readme(role),
            starter_prompts=services.PROMPTS[role],
            track_interactions=False,
        )
        creds = RegistrationRequestCredentials(
            agentverse_api_key=key, agent_seed_phrase=seed_for(role)
        )
        try:
            register_agent(req, cfg, creds)
        except Exception as exc:
            raise SystemExit(
                f"Registration failed for {role} ({type(exc).__name__}). Check key write permissions and mailbox quota."
            ) from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--register",
        action="store_true",
        help="Publish the three Agentverse mailbox profiles",
    )
    parser.add_argument("--serve", action="store_true", help="Run the mailbox agents")
    args = parser.parse_args()
    store.VISITOR_LIMIT = 10  # Reserve the other 40 calls for the three cloud agents.
    store.DB = engine.ROOT / ".runtime/marketplace.sqlite"
    agents = build(public=True)
    for role, agent in agents.items():
        print(role, agent.address)
    if args.register:
        publish(agents)
    if args.serve:
        Bureau(
            agents=list(agents.values()),
            host="127.0.0.1",
            port=8420,
            network="testnet",
            registration_policy=BatchAlmanacApiRegistrationPolicy(),
        ).run()
