import asyncio
import logging
import subprocess
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import engine as e
from . import lab, planner, sources, store
from .planner import Plan


async def worker():
    while True:
        try:
            await asyncio.to_thread(store.poll)
        except Exception:
            logging.exception("Paper monitor failed. Retrying.")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(worker())
    yield
    task.cancel()
    if hasattr(app.state, "team"):
        await app.state.team.close()
        del app.state.team


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def local(request: Request, next_call):
    if request.method != "GET" and request.headers.get("x-hunch") != "studio":
        return JSONResponse({"detail": "Local requests only"}, 403)
    res = await next_call(request)
    res.headers["Cache-Control"] = "no-store"
    return res


class Prompt(BaseModel):
    idea: str = Field(min_length=1, max_length=12000)
    pattern: list[float] = Field(default_factory=list, max_length=80)
    dates: list[date] = Field(default_factory=list, max_length=800)
    market: str
    previous: e.Rule | Plan | None = None


class Backtest(BaseModel):
    rule: e.Rule | Plan
    period: Literal["all", "early", "late"] = "all"
    save: bool = False


class Listing(BaseModel):
    rule: e.Rule | Plan
    credits: int = Field(ge=0, le=100)


@app.get("/api/state")
def state():
    with store.db() as conn:
        data = {
            k: store.items(conn, store.OWNER, k) for k in ["agents", "listings", "runs"]
        }
    return {
        **data,
        "asi": bool(e.os.getenv("ASI1_API_KEY")),
        "av": bool(e.os.getenv("AGENTVERSE_API_KEY")),
    }


@app.get("/api/markets")
async def markets():
    def get(m):
        bars, source = e.history(m)
        ts = bars[-1][0]
        previous = next((b for b in bars if b[0] == ts - 24 * e.HOUR), None)
        last = bars[-1][2]
        return dict(
            id=m,
            title=e.MARKETS[m],
            series=[b[2] for b in bars if b[0] >= ts - 48 * e.HOUR],
            price=last,
            change=100 * (last / previous[2] - 1) if previous else None,
            asof=ts + e.HOUR,
            source=source,
            url=e.path(m),
        )

    return await asyncio.gather(*(asyncio.to_thread(get, m) for m in e.MARKETS))


@app.exception_handler(sources.Unavailable)
async def unavailable(request, exc):
    return JSONResponse({"detail": str(exc)}, 422)


@app.post("/api/read-image")
async def read_image(request: Request):
    data = await request.body()
    if len(data) > 4_000_000 or not data.startswith((b"\xff\xd8", b"\x89PNG")):
        raise HTTPException(422, "Use a JPEG or PNG smaller than 4 MB.")
    cmd = ["tesseract", "stdin", "stdout", "--psm", "11"]
    try:
        result = await asyncio.to_thread(
            subprocess.run, cmd, input=data, capture_output=True, check=True, timeout=20
        )
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(
            422,
            "Local text recognition requires Tesseract. Paste text or use Draw.",
        )
    return {"text": result.stdout.decode()[:10000]}


class Search(BaseModel):
    query: str = Field(min_length=2, max_length=130)


@app.post("/api/headlines")
def headlines(body: Search):
    return sources.headlines(body.query)


@app.post("/api/review")
def review(rule: Plan):
    return lab.review(rule, "Reviewed rules")


@app.post("/api/research")
def research(body: Prompt):
    if body.pattern and body.dates:
        raise HTTPException(
            422, "Choose either event dates or a drawing for this test."
        )
    try:
        rule, provider = planner.plan(
            body.idea, body.market, body.previous, body.pattern, body.dates
        )
    except ValidationError:
        raise HTTPException(
            422,
            "Check the ticker, dates and drawing. The drawing needs a change in height.",
        )
    if isinstance(rule, Plan):
        return lab.review(rule, provider)
    bars, source = e.history(rule.market)
    return dict(rule=rule, provider=provider, source=source, **e.research(rule, bars))


@app.post("/api/backtest")
def test(body: Backtest):
    if isinstance(body.rule, Plan):
        if body.rule.kind == "question" or (
            body.rule.kind == "dates" and not body.rule.dates
        ):
            raise HTTPException(422, "Confirm the trigger and dates before testing.")
        result = lab.simulate(body.rule, body.period)
        source = result["source"]
    else:
        bars, source = e.history(body.rule.market)
        cut = int(len(bars) * 0.8)
        selected = {"all": bars, "early": bars[:cut], "late": bars[cut:]}[body.period]
        if len(selected) < 3:
            raise HTTPException(400, "Insufficient price history.")
        result = e.replay(body.rule, selected)
    if body.save:
        store.record(
            store.OWNER,
            "runs",
            body.rule,
            period=body.period,
            pnl=result["pnl"],
            count=len(result["trades"]),
            source=source,
        )
    return dict(source=source, period=body.period, rule=body.rule) | result


@app.post("/api/agents")
def deploy(rule: e.Rule | Plan):
    if isinstance(rule, Plan) and not lab.dataset(rule)[4]:
        raise HTTPException(
            422, "This signal has no current feed. Historical testing only."
        )
    return store.deploy(store.OWNER, rule)


@app.post("/api/agents/{uid}/{action}")
def manage(uid: str, action: str):
    try:
        return store.change(store.OWNER, uid, action)
    except ValueError as err:
        raise HTTPException(400, str(err))


@app.post("/api/listings")
def publish(body: Listing):
    return store.record(store.OWNER, "listings", body.rule, credits=body.credits)


class Question(BaseModel):
    text: str = Field(min_length=1, max_length=800)


@app.post("/api/chat")
async def chat(body: Question):
    if not hasattr(app.state, "team"):
        from .private import LocalTeam

        app.state.team = LocalTeam()
    try:
        return {"reply": await app.state.team.send(body.text)}
    except TimeoutError:
        raise HTTPException(504, "Agent timeout. Check status before retrying.")
