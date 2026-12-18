"""Daily event studies and forward paper accounts share one execution clock."""

import re
import statistics
from bisect import bisect_left
from datetime import date

from . import sources as src
from .engine import FEE, START

WEEK = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def describe(r):
    signal = r.driver or r.market
    trigger = {
        "fed_cut": "a Fed rate cut announcement",
        "fed_hike": "a Fed rate hike announcement",
        "dates": "a confirmed event date",
        "headlines": f"a headline containing all words in “{r.query}”",
        "posts": f"an original Trump tweet containing “{r.phrase}”",
        "weekday": "each " + WEEK[r.weekday],
        "shape": f"a {r.window}-session pattern with at least 0.85 correlation to your drawing",
        "streak": f"{r.window} consecutive {'up' if r.direction == 'rise' else 'down'} sessions in {signal}",
        "move": f"a {r.direction} of at least {r.threshold:g}% in {signal} over {r.window} session(s)",
        "question": "an event you define",
    }[r.kind]
    action = "Buy" if r.side == "long" else "Simulate a short on"
    return f"Watch for {trigger}. {action} {r.market} with {r.size:g}% of cash at the following close. Exit {r.hold} session{'s' if r.hold != 1 else ''} later."


def shape(values, pattern):
    if len(pattern) < 3 or max(values) == min(values):
        return False
    scaled = []
    for i in range(len(values)):
        x = i * (len(pattern) - 1) / (len(values) - 1)
        left = int(x)
        scaled.append(
            pattern[left]
            + (pattern[min(left + 1, len(pattern) - 1)] - pattern[left]) * (x - left)
        )
    if max(scaled) == min(scaled):
        return False
    return statistics.correlation(values, scaled) >= 0.85


def signals(r, rows):
    days = [row[0] for row in rows]
    evidence = {}
    links = [dict(text=r.market + " daily prices", url=src.quote_url(r.market))]
    watch = r.kind not in ("dates", "posts", "question")
    note = ""

    def mark(i, text, url=""):
        evidence.setdefault(i, dict(day=days[i], text=text, url=url))

    def add_event(day, text, url=""):
        i = bisect_left(days, day)
        if days[0] <= day <= days[-1] and i < len(days):
            mark(i, day + " · " + text, url)

    if r.kind.startswith("fed"):
        changes, live = src.decisions()
        links.append(dict(text="Fed decisions", url=src.FED + "openmarket.htm"))
        for day, bp in changes.items():
            if (bp < 0) == (r.kind == "fed_cut"):
                add_event(day, f"Fed {bp:+d} bps", src.statement(day))
        watch = live
        note = (
            "Matched official statement dates to Fed target changes."
            if live
            else "Saved decision calendar. Live updates unavailable."
        )
    elif r.kind == "dates":
        for day in r.dates:
            add_event(day.isoformat(), "Provided date")
        note = "Your dates are treated as public by the end of the stated day. Verify each one. Selecting only good examples biases the result."
    elif r.kind == "headlines":
        tokens = set(re.findall(r"\w+", r.query.casefold()))
        if not tokens or len(r.query) < 2:
            raise src.Unavailable("Enter keywords for the headline trigger.")
        items = src.headlines(r.query)
        for item in items:
            if not tokens.issubset(re.findall(r"\w+", item["text"].casefold())):
                continue
            j = bisect_left(days, item["day"])
            if j < len(days) and item["day"] >= days[0]:
                if item["stamp"] > src.settled(days[j], r.market):
                    j += 1
                if j < len(days):
                    mark(j, item["text"], item["url"])
        links.append(dict(text="Headline search", url=src.news_link(r.query)))
        note = f"Based on {len(items)} recent Google News results, up to 100. This tests headline mentions, not whether the reported event happened. Repeated coverage can span several days. The sample changes as reports rotate out."
        watch = bool(items)
    elif r.kind == "posts":
        for day, text, url in src.hits(r.phrase):
            add_event(day, text, url)
        links.append(dict(text="Trump Twitter archive", url=src.ARCHIVE))
        note = "Original archived tweets, Jan 2017 – Jan 2021. Exact phrase, excluding retweets and truncated words. This cannot establish what was spoken."
    elif r.kind == "weekday":
        for i, day in enumerate(days):
            if date.fromisoformat(day).weekday() == r.weekday:
                mark(i, WEEK[r.weekday])
    elif r.kind == "shape":
        if len(r.pattern) < 3 or r.window < 3:
            raise src.Unavailable("Draw a line and choose at least three sessions.")
        for i in range(r.window - 1, len(days)):
            if shape([c for _, c in rows[i - r.window + 1 : i + 1]], r.pattern):
                mark(i, "Shape matched")
        note = "Matches relative shape regardless of price level or scale. The entire line must occur before entry."
    elif r.kind in ("move", "streak"):
        driver = r.driver or r.market
        series = rows
        if driver != r.market:
            series, source = src.prices(driver)
            watch = source == "daily"
            links.append(
                dict(
                    text=driver + " signal prices · " + source,
                    url=src.quote_url(driver),
                )
            )
        sign = 1 if r.direction == "rise" else -1
        for i in range(r.window, len(series)):
            day, c = series[i]
            start = i - r.window
            move = (c / series[start][1] - 1) * 100
            hit = (
                sign * move >= r.threshold - 1e-9
                if r.kind == "move"
                else all(
                    sign * (series[j][1] - series[j - 1][1]) > 0
                    for j in range(start + 1, i + 1)
                )
            )
            if hit:
                j = bisect_left(days, day)
                if j < len(days) and day >= days[0]:
                    # Require the signal source to have closed before processing a target bar.
                    if src.settled(days[j], r.market) < src.settled(day, driver):
                        j += 1
                    if j < len(days):
                        mark(j, f"{driver} {move:+.2f}% in {r.window} session(s)")
    return evidence, links, watch, note


def dataset(r, period="all"):
    rows, source = src.prices(r.market)
    cut = int(len(rows) * 0.8)
    rows = {"early": rows[:cut], "late": rows[cut:], "all": rows}[period]
    if len(rows) < 3:
        raise src.Unavailable(
            "Too few prices in this period. Choose all available dates."
        )
    evidence, links, watch, note = signals(r, rows)
    return rows, source, evidence, links, watch and source == "daily", note


def net(r, entry, price):
    ratio = price / entry
    return max(-1, (ratio - 1) * (1 if r.side == "long" else -1) - FEE * (1 + ratio))


def advance(a, r, rows, i, evidence):
    day, price = rows[i]
    now = src.settled(day, r.market)
    position = a["position"]
    order = None
    if position:
        position["left"] -= 1
        if position["left"] <= 0 or net(r, position["buy"], price) <= -1:
            pnl = position["spent"] * net(r, position["buy"], price)
            a["cash"] += position["spent"] + pnl
            a["position"] = None
            order = dict(
                side="Exit",
                reason="Holding period complete"
                if position["left"] <= 0
                else "Allocation exhausted",
                pnl=pnl,
                **position,
            )
    elif a["pending"]:
        if i and src.settled(rows[i - 1][0], r.market) == a["last"]:
            spent = a["cash"] * r.size / 100
            a["cash"] -= spent
            a["position"] = dict(
                spent=spent, buy=price, entry=now, left=r.hold, signal=rows[i - 1][0]
            )
            order = dict(
                side="Buy" if r.side == "long" else "Short",
                reason="Previous signal",
                spent=spent,
            )
        else:
            a["skipped"] = a.get("skipped", 0) + 1
    a["pending"] = not a["position"] and i in evidence and a["cash"] > 0
    pos = a["position"]
    a["equity"] = a["cash"] + (
        pos["spent"] * (1 + net(r, pos["buy"], price)) if pos else 0
    )
    a["last"] = now
    if order:
        return dict(time=now, price=price, **order)


def simulate(r, period="all"):
    rows, source, signals_by_day, links, watch, note = dataset(r, period)
    state = dict(cash=START, equity=START, position=None, pending=False, skipped=0)
    peak = START
    dd = 0
    trades, curve, baseline = [], [], []
    first = (
        min(signals_by_day, default=len(rows))
        if r.kind in ("headlines", "posts")
        else 0
    )
    last = (
        max(signals_by_day, default=-1)
        if r.kind in ("headlines", "posts")
        else len(rows) - 1
    )
    for i, (_, price) in enumerate(rows):
        if first <= i - r.hold - 1 <= last:
            baseline.append(100 * net(r, rows[i - r.hold][1], price))
        order = advance(state, r, rows, i, signals_by_day)
        if order and order["side"] == "Exit":
            trades.append(dict(**order, exit=order["time"], sell=price))
        value = state["equity"]
        peak = max(peak, value)
        dd = max(dd, 100 * (1 - value / peak))
        curve.append(dict(time=state["last"], value=round(value, 6)))
    returns = [100 * t["pnl"] / t["spent"] for t in trades]
    avg = statistics.mean(returns) if returns else None
    ordinary = statistics.mean(baseline) if baseline else None
    n = len(trades)
    if not n:
        verdict = (
            "No completed trades. There is no evidence of a profit in this sample."
        )
    elif n < 20:
        verdict = f"Only {n} completed trade{'s' if n != 1 else ''}. Too few to draw a confident conclusion."
    elif avg <= 0:
        verdict = "The average trade lost money after assumed costs."
    elif ordinary is None or avg <= ordinary:
        verdict = "Profitable on average, but ordinary entries did at least as well."
    else:
        verdict = "The average trade beat ordinary entries here. Check the final 20% before trusting the pattern."
    return dict(
        source=source,
        rule=r,
        period=period,
        summary=describe(r),
        matches=len(signals_by_day),
        observations=len(rows),
        price=rows[-1][1],
        asof=state["last"],
        curve=curve,
        trades=trades[::-1],
        open=state["position"],
        end=value,
        pnl=value - START,
        win=100 * sum(x > 0 for x in returns) / n if n else None,
        drawdown=dd,
        skipped=state["skipped"],
        fee=FEE,
        insight=dict(
            start=rows[0][0],
            end=rows[-1][0],
            watch=watch,
            note=note,
            links=links,
            examples=[
                signals_by_day[i] for i in sorted(signals_by_day, reverse=True)[:40]
            ],
            average=avg,
            ordinary=ordinary,
            count=n,
            verdict=verdict,
            median=statistics.median(returns) if returns else None,
            worst=min(returns, default=None),
        ),
    )


def review(r, provider):
    if (
        r.kind == "question"
        or (r.kind == "dates" and not r.dates)
        or (r.kind == "posts" and not r.phrase)
    ):
        return dict(
            rule=r,
            provider=provider,
            summary=describe(r),
            needs=r.question or "Which dates count? Add dated evidence first.",
        )
    try:
        result = simulate(r)
    except src.Unavailable as exc:
        return dict(rule=r, provider=provider, summary=describe(r), needs=str(exc))
    return {
        k: result[k]
        for k in (
            "rule",
            "summary",
            "insight",
            "source",
            "matches",
            "observations",
            "price",
            "asof",
        )
    } | {"provider": provider}


def tick(a, r, data):
    rows, _, events, _, watch, _ = data
    if not watch:
        a["note"] = "Waiting for current prices and signal data"
        return
    now = src.settled(rows[-1][0], r.market)
    if now <= a["last"]:
        return
    order = advance(a, r, rows, len(rows) - 1, events)
    if order:
        a["events"].insert(0, order)
    a["note"] = (
        "Holding paper position"
        if a["position"]
        else "Signal found · enter at next daily close"
        if a["pending"]
        else "Watching daily closes"
    )
