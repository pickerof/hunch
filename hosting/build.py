"""Build a source-only bundle for the single-agent Python 3.10 runtime."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "hunch"
BUDGET = {"research": 20, "backtest": 10, "paper": 10}


def part(name, begin="", end=""):
    source = (SRC / (name + ".py")).read_text()
    return source[source.index(begin) : source.index(end) if end else None]


def build(role):
    engine = (
        "import json, math, os, re, time, httpx\nfrom typing import Literal\n"
        "from pydantic import BaseModel, ConfigDict, Field\n"
        + part("engine", "BASE =", "_cache =")
        + """
def history(market):
    now = int(time.time())
    response = httpx.get(path(market), timeout=6)
    response.raise_for_status()
    bars = parse_bars(response.json(), market, now)
    return bars, "testnet" if now - bars[-1][0] - HOUR < HOUR else "stale"

"""
        + part("engine", "def move(")
    )
    planner = (
        part("planner")
        .replace("from . import engine", "import engine")
        .replace('os.environ["ASI1_API_KEY"]', 'os.getenv("ASI1_API_KEY")')
    )
    lab = (
        part("lab")
        .replace("from . import sources", "import sources")
        .replace("from .engine import", "from engine import")
    )
    decisions = json.loads((SRC / "data/decisions.json").read_text())
    sources = (
        "import csv, json, math, os, re, time, httpx\n"
        "from datetime import timezone, datetime, timedelta\nUTC = timezone.utc\n"
        + part("sources", "FED =", "def get(")
        + """
def get(url):
    response = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
    response.raise_for_status()
    if len(response.content) > 8000000:
        raise Unavailable("Response too large.")
    return response.content

"""
        + part("sources", "def symbol(", "    saved = CACHE")
        + part("sources", "    try:\n        a = json.loads", "        CACHE.mkdir")
        + """    except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError):
        raise Unavailable(f"No daily USD history available for {m}. Check the ticker or try again.")
"""
        + part("sources", '    if source == "daily"', "@lru_cache").replace(
            'json.loads((DATA / "decisions.json").read_text())', repr(decisions)
        )
        + """
def posts():
    rows = []
    data = get(POSTS).decode()
    for row in csv.reader(data.splitlines(), skipinitialspace=True):
"""
        + part("sources", "            if len(row) != 4", "def news_link")
    )
    market = (
        "import engine, lab, planner, sources, json\n"
        + part("market", "EXAMPLE =", "PER_MINUTE =")
        + part("market", "def card(", "def paper_preview(")
        + part("market", "def display(")
    )
    entry = (
        (HERE / "agent.py")
        .read_text()
        .replace('"__ROLE__"', repr(role))
        .replace("LIMIT = 0", f"LIMIT = {BUDGET[role]}")
    )
    files = {
        "agent.py": entry,
        "engine.py": engine,
        "sources.py": sources,
        "planner.py": planner,
        "lab.py": lab,
        "market.py": market,
    }
    for name, body in files.items():
        compile(body, name, "exec")
    return files
