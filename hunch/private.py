"""In-process ACP client. Starts only queue readers, never registration or mailbox loops."""

import asyncio

from uagents import Agent, Context
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    TextContent,
)

from .agents import build, seed_for


class LocalTeam:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.reply = None
        self.team = build()
        self.client = Agent(
            name="Hunch local client",
            seed=seed_for("client"),
            enable_agent_inspector=False,
            report_events=False,
        )
        coordinator = self.team["research"].address

        @self.client.on_message(model=ChatMessage)
        async def receive(ctx: Context, sender: str, msg: ChatMessage):
            if (
                sender == coordinator
                and self.reply
                and not self.reply.done()
                and ctx.session == self.session
            ):
                self.reply.set_result(msg.text())

        @self.client.on_message(model=ChatAcknowledgement)
        async def ack(ctx: Context, sender: str, msg: ChatAcknowledgement):
            pass

        for agent in [self.client, *self.team.values()]:
            agent.update_loop(asyncio.get_running_loop())
            agent.include(agent._protocol)
            agent.start_message_receivers()

    async def send(self, text):
        async with self.lock:
            self.reply = asyncio.get_running_loop().create_future()
            context = self.client._build_context()
            self.session = context.session
            await context.send(
                self.team["research"].address,
                ChatMessage(content=[TextContent(text=text)]),
            )
            return await asyncio.wait_for(self.reply, 45)

    async def close(self):
        tasks = [a._message_queue_task for a in [self.client, *self.team.values()]]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
