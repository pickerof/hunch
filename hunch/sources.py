"""Read-only, fixed-host data adapters. Calendar labels are UTC dates."""

import csv
import json
import math
import os
import re
import time
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from functools import lru_cache
from urllib.parse import quote
from xml.etree import ElementTree

import httpx

from .engine import ROOT

DATA = ROOT / "hunch/data"
CACHE = ROOT / ".runtime/research"
FED = "https://www.federalreserve.gov/monetarypolicy/"
ARCHIVE = "https://github.com/MarkHershey/CompleteTrumpTweetsArchive"
POSTS = "https://raw.githubusercontent.com/MarkHershey/CompleteTrumpTweetsArchive/master/data/realDonaldTrump_in_office.csv"
CRYPTO = {"BTC", "ETH", "SOL", "DOGE", "XRP", "ADA", "BNB", "LTC", "AVAX", "LINK"}
_cache = {}


class Unavailable(ValueError):
    pass


def get(url, limit=8_000_000):
    if os.getenv("HUNCH_OFFLINE") == "1":
        raise Unavailable("Offline")
    with httpx.stream(
        "GET", url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6
    ) as r:
        r.raise_for_status()
        data = bytearray()
        for chunk in r.iter_bytes():
            data.extend(chunk)
            if len(data) > limit:
                raise Unavailable("Source response too large")
    return bytes(data)


def symbol(m):
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,11}", m):
        raise Unavailable("Enter a US ticker like AAPL or a crypto symbol like BTC.")
    return m + "-USD" if m in CRYPTO else m


def quote_url(m):
    return (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        + symbol(m)
        + "?range=10y&interval=1d"
    )


def settled(day, m):
    # Conservative UTC cutoff, including a buffer for US closing auctions.
    return int(datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp()) + (
        86400 if symbol(m).endswith("-USD") else 21 * 3600
    )


def prices(m):
    url = quote_url(m)
    now = time.time()
    key = (m, os.getenv("HUNCH_OFFLINE"))
    if key in _cache and now - _cache[key][0] < 600:
        return _cache[key][1]
    saved = CACHE / (m + ".json")
    try:
        a = json.loads(get(url))["chart"]["result"][0]
        if a["meta"]["currency"] != "USD" or a["meta"]["symbol"].upper() != symbol(m):
            raise Unavailable("Choose a USD ticker.")
        rows = {}
        for stamp, c in zip(a["timestamp"], a["indicators"]["quote"][0]["close"]):
            day = datetime.fromtimestamp(stamp, UTC).date().isoformat()
            if c and math.isfinite(c) and c > 0 and settled(day, m) <= now:
                rows[day] = c
        if len(rows) < 3:
            raise ValueError
        data = sorted(rows.items())
        source = "daily"
        CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
        saved.write_text(json.dumps(data))
    except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError, OSError):
        path = saved if saved.exists() else DATA / ("daily-" + m + ".json")
        if not path.exists():
            raise Unavailable(
                f"No daily USD price history for {m}. Check the ticker or choose another market."
            )
        data = json.loads(path.read_text())
        source = "saved daily"
    if source == "daily" and now - settled(data[-1][0], m) > 86400 * (
        2 if symbol(m).endswith("-USD") else 5
    ):
        source = "stale daily"
    if len(_cache) > 120:
        _cache.clear()
    _cache[key] = (now, (data, source))
    return data, source


def statement(day):
    return (
        "https://www.federalreserve.gov/newsevents/pressreleases/monetary"
        + day.replace("-", "")
        + "a.htm"
    )


def decisions():
    # The rate table lists effective dates. Require a matching statement on the prior day.
    key = ("fed", os.getenv("HUNCH_OFFLINE"))
    if key in _cache and time.time() - _cache[key][0] < 3600:
        return _cache[key][1]
    events = dict(json.loads((DATA / "decisions.json").read_text()))
    ok = False
    try:
        rates = get(FED + "openmarket.htm").decode()
        calendar = get(FED + "fomccalendars.htm").decode()
        for year, table in re.findall(r"<h4>(20\d\d)</h4>(.*?)</table>", rates, re.S):
            if int(year) < 2024:
                continue
            for row in table.split("</tr>")[1:-1]:
                fields = re.findall("<td[^>]*>([^<]+)", row)
                if len(fields) < 3:
                    continue
                when, up, down = fields[:3]
                day = datetime.strptime(
                    year + " " + when, "%Y %B %d"
                ).date() - timedelta(days=1)
                if (
                    statement(day.isoformat()).split("/")[-1] in calendar
                    and day <= datetime.now(UTC).date()
                ):
                    events[day.isoformat()] = int(up) - int(down)
                    ok = True
    except (ValueError, httpx.HTTPError):
        pass
    _cache[key] = (time.time(), (events, ok))
    return events, ok


@lru_cache(1)
def posts():
    p = CACHE / "posts.csv"
    if not p.exists():
        try:
            data = get(POSTS)
            if not data.startswith(b"ID, Time, Tweet URL"):
                raise ValueError
            CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
            p.write_bytes(data)
        except (httpx.HTTPError, ValueError):
            raise Unavailable(
                "The post archive is unavailable. Paste dated posts instead."
            )
    rows = []
    with p.open(newline="") as f:
        for row in csv.reader(f, skipinitialspace=True):
            if len(row) != 4 or row[3].startswith("RT @"):
                continue
            match = re.fullmatch(
                r"https://twitter.com/realDonaldTrump/status/(\d+)", row[2]
            )
            if not match:
                continue
            # Snowflake timestamps avoid ambiguity about the archive's timezone.
            stamp = ((int(match[1]) >> 22) + 1288834974657) / 1000
            rows.append(
                (datetime.fromtimestamp(stamp, UTC).date().isoformat(), row[3], row[2])
            )
    return rows


def hits(phrase):
    if not phrase.strip():
        return []
    pattern = re.compile(
        r"(?<![\w-])" + re.escape(phrase.strip()) + r"(?![\w…-]|\.\.\.)", re.I
    )
    return [
        (day, text[:180], link) for day, text, link in posts() if pattern.search(text)
    ]


def news_link(q):
    return (
        "https://news.google.com/rss/search?q="
        + quote(q, safe="")
        + "&hl=en-US&gl=US&ceid=US:en"
    )


def headlines(q):
    key = ("headlines", q, os.getenv("HUNCH_OFFLINE"))
    if key in _cache and time.time() - _cache[key][0] < 600:
        return _cache[key][1]
    url = news_link(q)
    found = []
    try:
        xml = ElementTree.fromstring(get(url, 2_000_000))
        for item in xml.findall("./channel/item"):
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            when = parsedate_to_datetime(item.findtext("pubDate", "")).astimezone(UTC)
            if (
                title
                and link.startswith("https://news.google.com/")
                and when <= datetime.now(UTC)
            ):
                found.append(
                    dict(
                        day=when.date().isoformat(),
                        text=title[:210],
                        url=link,
                        stamp=int(when.timestamp()),
                    )
                )
    except (ValueError, TypeError, ElementTree.ParseError, httpx.HTTPError):
        raise Unavailable(
            "Headline search is unavailable. Paste confirmed dates or try a shorter search."
        )
    results = sorted(found, key=lambda x: x["stamp"], reverse=True)[:100]
    if len(_cache) > 120:
        _cache.clear()
    _cache[key] = (time.time(), results)
    return results
