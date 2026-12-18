"use client";
import { useState, useEffect, useRef } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Boxes,
  ChartSpline,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  CirclePause,
  CirclePlay,
  CircleStop,
  Clock3,
  Copy,
  History,
  LayoutGrid,
  LoaderCircle,
  MessageSquare,
  PanelLeft,
  Plus,
  RefreshCcw,
  Search,
  Settings2,
  ShoppingBag,
  Sparkles,
  TrendingDown,
  TrendingUp,
  Wallet,
  Waypoints,
  X,
  Zap,
} from "lucide-react";
import { Mark, Spark, Terrain, Token, Curve } from "./visuals";

import {
  Capture,
  Research,
  Evidence,
  description,
  type Idea as Rule,
  type Insight,
} from "./lab";
type Market = {
  id: string;
  title: string;
  price: number;
  source: string;
  asof: number;
  change: number | null;
  series: number[];
  url: string;
};
type Study = {
  insight?: Insight;
  needs?: string;
  provider: string;
  source: string;
  rule: Rule;
  summary: string;
  matches: number;
  observations: number;
  price: number;
  asof: number;
};
type Result = Study & {
  end: number;
  pnl: number;
  drawdown: number;
  win: number | null;
  period: string;
  skipped: number;
  open: unknown;
  curve: { time: number; value: number }[];
  trades: {
    entry: number;
    buy: number;
    exit: number;
    sell: number;
    pnl: number;
  }[];
};
type Saved = { id: string; rule: Rule; created: number };
type Agent = Saved & {
  state: string;
  note: string;
  equity: number;
  last: number;
  events: { time: number; side: string; reason: string; price: number }[];
  position: null | { entry: number; due: number };
};
type Run = Saved & { period: string; pnl: number; count: number };
type Listing = Saved & { credits: number };
type State = {
  agents: Agent[];
  runs: Run[];
  listings: Listing[];
  asi: boolean;
  av: boolean;
};
const pages = [
  "Strategy studio",
  "Research",
  "Backtests",
  "My agents",
  "Marketplace",
];
const icons = [LayoutGrid, Search, ChartSpline, Boxes, ShoppingBag];
const titles: Record<string, string> = {
  BTC: "Bitcoin",
  AAPL: "Apple",
  SPY: "S&P 500 ETF",
  NVDA: "Nvidia",
  TSLA: "Tesla",
  ETH: "Ethereum",
  SOL: "Solana",
  "990191699": "Variational token launch by Dec 31, 2026",
  "990186926": "S&P 500 beats gold and BTC in 2026",
};
const seed: Rule = {
  name: "Bitcoin dip buyer",
  market: "BTC",
  direction: "drop",
  threshold: 1,
  window: 2,
  hold: 6,
  size: 10,
};
const templates: Rule[] = [
  seed,
  {
    ...seed,
    name: "Ethereum breakout",
    market: "ETH",
    direction: "rise",
    threshold: 1.5,
    window: 4,
    hold: 12,
  },
  {
    ...seed,
    name: "Solana pullback",
    market: "SOL",
    threshold: 2,
    window: 3,
    hold: 8,
  },
  {
    ...seed,
    name: "Launch odds recovery",
    market: "990191699",
    threshold: 3,
    window: 1,
    hold: 4,
  },
  {
    ...seed,
    name: "S&P momentum",
    market: "990186926",
    threshold: 2,
    direction: "rise",
    window: 1,
    hold: 2,
  },
];
const isEvent = (s: string) => !!s.match(/^\d/);
const label = (s: string) => (isEvent(s) ? titles[s] : s);
const money = (x: number) =>
  x.toLocaleString("en-US", { style: "currency", currency: "USD" });
const delta = (x: number) => (x > 0 ? "+" : "") + money(x);
const pct = (x: number) => (x > 0 ? "+" : "") + x.toFixed(2) + "%";
const color = (x: number) => (x < 0 ? "neg" : x === 0 ? "" : "pos");
const price = (m: string, n: number) =>
  isEvent(m) ? (n * 100).toFixed(1) + "¢" : money(n);
const time = (t: number) =>
  new Date(t * 1000).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "2-digit",
    timeZone: "UTC",
    timeZoneName: "short",
    hour: "numeric",
    minute: "2-digit",
  });
const sentence = (r: Rule) =>
  r.kind
    ? description(r)
    : "Buy " +
      (isEvent(r.market) ? "YES" : r.market) +
      " after a " +
      r.threshold +
      (isEvent(r.market) ? "¢" : "%") +
      " " +
      r.direction +
      " in " +
      r.window +
      "h, sell after " +
      r.hold +
      "h.";
const source = (s: string) =>
  s?.includes("daily")
    ? "Yahoo Finance · " + s
    : s === "testnet"
      ? "1024EX testnet"
      : s === "snapshot"
        ? "Saved snapshot"
        : "Stale testnet data";
async function api(url: string, body?: unknown) {
  const res = await fetch(
    "/api/" + url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Hunch": "studio" },
          body: JSON.stringify(body),
        }
      : { cache: "no-store" },
  );
  const data = await res.json().catch(() => ({}));
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check the rule values and the local API connection.",
    );
  return data;
}
export default function App() {
  const [page, setPage] = useState(0),
    [menu, setMenu] = useState(false),
    [compact, setCompact] = useState(false);
  const [markets, setMarkets] = useState<Market[]>([]),
    [state, setState] = useState<State>({
      agents: [],
      listings: [],
      runs: [],
      asi: false,
      av: false,
    });
  const [pattern, setPattern] = useState<number[]>([]),
    [dates, setDates] = useState<string[]>([]),
    [captureId, setCaptureId] = useState(0);
  function clearInputs() {
    setPattern([]);
    setDates([]);
    setCaptureId((i) => i + 1);
  }
  const [idea, setIdea] = useState(""),
    [rule, setRule] = useState(seed),
    [study, setStudy] = useState<Study>(),
    [result, setResult] = useState<Result>(),
    [previous, setPrevious] = useState<Result>();
  const [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [offline, setOffline] = useState(false),
    [filter, setFilter] = useState("All"),
    [period, setPeriod] = useState("all");
  const [dialog, setDialog] = useState(""),
    [credits, setCredits] = useState(5),
    [inspected, setInspected] = useState(""),
    [expanded, setExpanded] = useState(false);
  const [chat, setChat] = useState<{ role: string; text: string }[]>([]),
    [message, setMessage] = useState("");
  const [frame, setFrame] = useState(0),
    [playing, setPlaying] = useState(false);
  const chatEnd = useRef<HTMLDivElement>(null);
  useEffect(() => {
    chatEnd.current?.scrollIntoView({ block: "nearest" });
  }, [chat, dialog]);
  useEffect(() => {
    if (!playing || !result || dialog !== "replay") return;
    const size = result.curve.length;
    const id = setInterval(
      () =>
        setFrame((v) =>
          Math.min(size - 1, v + Math.max(1, Math.ceil(size / 160))),
        ),
      100,
    );
    return () => clearInterval(id);
  }, [playing, result, dialog]);
  useEffect(() => {
    if (result && frame >= result.curve.length - 1) setPlaying(false);
  }, [result, frame]);
  function send(text: string) {
    if (!text.trim() || busy) return;
    task("Contacting the private agents…", async () => {
      setMessage("");
      setChat((h) => [...h, { role: "You", text }]);
      try {
        const data = await api("chat", { text });
        setChat((h) => [...h, { role: "Hunch", text: data.reply }]);
      } catch {
        setChat((h) => [
          ...h,
          {
            role: "Hunch",
            text: "No reply. Check status before sending another request.",
          },
        ]);
      }
    });
  }
  const input = useRef<HTMLTextAreaElement>(null);
  const refresh = async () => {
    try {
      setState(await api("state"));
      setOffline(false);
    } catch {
      setOffline(true);
    }
  };
  const quotes = async () => {
    try {
      setMarkets(await api("markets"));
    } catch {
      setError("Market data is unavailable. Check the API connection.");
    }
  };
  useEffect(() => {
    refresh();
    quotes();
    const id = setInterval(refresh, 15000),
      mid = setInterval(quotes, 60000);
    return () => {
      clearInterval(id);
      clearInterval(mid);
    };
  }, []);
  useEffect(() => {
    function esc(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setDialog("");
        setMenu(false);
      }
    }
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);
  function go(i: number) {
    setPage(i);
    setMenu(false);
    setError("");
    window.scrollTo(0, 0);
  }
  function reset() {
    clearInputs();
    setIdea("");
    setStudy(undefined);
    setResult(undefined);
    setPrevious(undefined);
    setRule(seed);
    setPeriod("all");
    go(0);
    setTimeout(() => input.current?.focus(), 50);
  }
  async function task(info: string, fn: () => Promise<void>) {
    if (busy) return;
    setBusy(info);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Please try again.");
    } finally {
      setBusy("");
    }
  }
  function choose(r: Rule) {
    clearInputs();
    setRule(r);
    setIdea(sentence(r));
    setStudy(undefined);
    setResult(undefined);
    setPrevious(undefined);
    setPeriod("all");
    go(0);
    setTimeout(() => input.current?.focus(), 50);
  }
  function edit(r: Rule) {
    clearInputs();
    setPattern(r.pattern || []);
    setDates(r.dates || []);
    setRule(r);
    setIdea(sentence(r));
    setStudy(undefined);
    go(1);
  }
  function research() {
    if (!idea.trim() && !pattern.length && !dates.length) {
      setError("Type a thought, paste a screenshot or draw a pattern first.");
      input.current?.focus();
      return;
    }
    task("Reading your hunch and checking the evidence…", async () => {
      const data: Study = await api("research", {
        idea:
          idea.trim() ||
          (pattern.length
            ? "Test what happens after my sketch."
            : "Test the event dates I provided."),
        market: rule.market,
        pattern,
        dates,
        previous: page === 1 ? rule : undefined,
      });
      setRule(data.rule);
      setStudy(data);
      setResult(undefined);
      setPrevious(undefined);
      setPeriod("all");
      go(1);
    });
  }
  function review() {
    task("Checking historical evidence…", async () => {
      const data: Study = await api("review", rule);
      setRule(data.rule);
      setStudy(data);
      setDates(data.rule.dates || []);
      setPattern(data.rule.pattern || []);
      go(1);
    });
  }
  function test(r = rule, p = period) {
    task("Replaying historical prices…", async () => {
      const data: Result = await api("backtest", {
        rule: r,
        period: p,
        save: true,
      });
      setPrevious(result);
      setResult(data);
      setRule(r);
      setPeriod(p);
      setExpanded(false);
      go(2);
      await refresh();
    });
  }
  const changed = study && JSON.stringify(study.rule) !== JSON.stringify(rule);
  const selected = markets.find((m) => m.id === rule.market);
  const active = state.agents.filter((a) => a.state === "running").length;
  const tabs = (
    <div className="steps">
      {["Research", "Backtest", "Deploy"].map((s, i) => (
        <span key={s} className={page === i + 1 ? "current" : ""}>
          {i + 1} &nbsp;{s}
        </span>
      ))}
    </div>
  );
  const nav = (
    <>
      <div className="brand">
        <Mark />
        <b>Hunch</b>
        <button
          aria-label="Close navigation"
          className="mobile"
          onClick={() => setMenu(false)}
        >
          <X />
        </button>
      </div>
      <button className="new" onClick={reset}>
        <Plus size={17} />
        New strategy
      </button>
      <div className="caption">Workspace</div>
      {pages.map((name, i) => {
        const Icon = icons[i];
        return (
          <button
            key={name}
            className={"nav " + (page === i ? "selected" : "")}
            onClick={() =>
              i === 1 && !study && !rule.kind
                ? idea.trim()
                  ? research()
                  : go(0)
                : go(i)
            }
          >
            <Icon size={18} />
            {name}
            {i === 3 && !!active && <span className="count">{active}</span>}
          </button>
        );
      })}
      {!!state.runs.length && (
        <>
          <div className="caption">Recent tests</div>
          {state.runs.slice(0, 4).map((r) => (
            <button
              className="nav recent"
              key={r.id}
              onClick={() => test(r.rule, r.period)}
            >
              <History size={15} />
              <span>{r.rule.name}</span>
            </button>
          ))}
        </>
      )}
      <div className="bottom">
        <button className="nav" onClick={() => setDialog("chat")}>
          <MessageSquare size={17} />
          Private agent chat
        </button>
        <button className="nav" onClick={() => setDialog("connections")}>
          <Waypoints size={17} />
          Connections
        </button>
        <button className="nav" onClick={() => setDialog("help")}>
          <CircleHelp size={17} />
          How it works
        </button>
        <div className="profile">
          <span className="avatar">H</span>
          <div>
            <b>Hunch Lab</b>
            <small>Local workspace</small>
          </div>
        </div>
      </div>
    </>
  );
  const editor = (
    <div className="panel editor">
      <div className="split">
        <h3>
          <Settings2 size={18} /> Strategy rules
        </h3>
        <span className="muted">Long only</span>
      </div>
      <div className="fields">
        <label className="wide">
          Strategy name
          <input
            maxLength={64}
            value={rule.name}
            onChange={(e) => setRule({ ...rule, name: e.target.value })}
          />
        </label>
        <label className="wide">
          Market
          <select
            value={rule.market}
            onChange={(e) => setRule({ ...rule, market: e.target.value })}
          >
            {Object.entries(titles).map(([m, t]) => (
              <option value={m} key={m}>
                {t}
              </option>
            ))}
          </select>
        </label>
        <label>
          Enter after a
          <select
            value={rule.direction}
            onChange={(e) =>
              setRule({
                ...rule,
                direction: e.target.value as Rule["direction"],
              })
            }
          >
            <option value="drop">Price drop</option>
            <option value="rise">Price rise</option>
          </select>
        </label>
        {(["threshold", "window", "hold", "size"] as const).map((k, i) => (
          <label key={k}>
            {
              [
                "Move (" + (isEvent(rule.market) ? "¢" : "%") + ")",
                "Lookback (hours)",
                "Exit after (hours)",
                "Cash per trade (%)",
              ][i]
            }
            <input
              type="number"
              min={i === 0 ? 0.01 : 1}
              step={i === 0 ? 0.01 : 1}
              max={[99, 48, 168, 100][i]}
              value={rule[k] || ""}
              onChange={(e) => setRule({ ...rule, [k]: +e.target.value })}
            />
          </label>
        ))}
        <label>
          Sample
          <select value={period} onChange={(e) => setPeriod(e.target.value)}>
            <option value="all">All available</option>
            <option value="early">First 80%</option>
            <option value="late">Final 20%</option>
          </select>
        </label>
      </div>
      <button className="primary full" onClick={() => test()}>
        Run backtest <ArrowRight size={17} />
      </button>
    </div>
  );
  return (
    <div
      className={"app " + (compact ? "compact " : "") + (menu ? "drawer" : "")}
    >
      {menu && <div className="shade" onClick={() => setMenu(false)} />}
      <aside>{nav}</aside>
      <main>
        <header>
          <div className="row">
            <button
              className="icon"
              aria-label="Toggle navigation"
              onClick={() =>
                window.innerWidth <= 850 ? setMenu(!menu) : setCompact(!compact)
              }
            >
              <PanelLeft size={18} />
            </button>
            <span className="crumb">
              Workspace <ChevronRight size={14} />
            </span>
            <b>{pages[page]}</b>
          </div>
          <div className="row">
            <button className="feed" onClick={() => setDialog("connections")}>
              <i
                className={
                  markets.some((m) => m.source === "testnet")
                    ? "dot"
                    : "dot dim"
                }
              />
              {markets.some((m) => m.source === "testnet")
                ? "Market feeds"
                : "Data status"}
            </button>
            <button className="paper" onClick={() => setDialog("help")}>
              <Wallet size={15} />
              Paper trading
            </button>
          </div>
        </header>
        <div className="content">
          {offline && (
            <div className="alert">
              Local API offline. Start Hunch with npm run dev.
            </div>
          )}
          {error && (
            <div className="alert" role="alert">
              {error}
              <button aria-label="Dismiss" onClick={() => setError("")}>
                <X size={16} />
              </button>
            </div>
          )}
          {page === 0 && (
            <>
              <div className="hero">
                <Terrain />
                <div className="overline">
                  <Sparkles size={15} /> Strategy studio
                </div>
                <h1>
                  What’s your <em>hunch?</em>
                </h1>
                <p>
                  Say it in your own words. We’ll find the data and test the
                  idea.
                </p>
              </div>
              <div className="composer">
                <textarea
                  aria-label="Trading idea"
                  ref={input}
                  maxLength={12000}
                  value={idea}
                  placeholder="I feel like Bitcoin jumps whenever the Fed cuts rates…"
                  onChange={(e) => setIdea(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      research();
                    }
                  }}
                />
                <Capture
                  key={captureId}
                  idea={idea}
                  pattern={pattern}
                  setPattern={setPattern}
                  dates={dates}
                  setDates={setDates}
                  append={(text) =>
                    setIdea((old) =>
                      (old ? old + "\n" : "").concat(text).slice(0, 12000),
                    )
                  }
                  setError={setError}
                />
                <div className="split actionBar">
                  <div className="marketpick">
                    <Token id={rule.market} />
                    <span>{label(rule.market)} · default</span>
                    <ChevronDown size={14} />
                    <select
                      aria-label="Market"
                      value={rule.market}
                      onChange={(e) => {
                        const market = e.target.value;
                        setRule({ ...rule, market });
                        if (idea === sentence(rule)) setIdea("");
                      }}
                    >
                      {Object.entries(titles).map(([id, t]) => (
                        <option key={id} value={id}>
                          {t}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button className="primary" onClick={research}>
                    Research hunch <ArrowRight size={17} />
                  </button>
                </div>
              </div>
              <div className="examples">
                <span>Try a hunch</span>
                {[TrendingUp, TrendingDown, Zap].map((Icon, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      reset();
                      setIdea(
                        [
                          "I think that btc will rise if the next fed rates fall",
                          "It feels like Apple always goes up and then it goes down",
                          "Does Bitcoin go up after Trump tweets about tariffs?",
                        ][i],
                      );
                    }}
                  >
                    <Icon size={15} />
                    {["Fed cuts & BTC", "Apple reversal", "Trump tweets"][i]}
                  </button>
                ))}
              </div>
              <small className="privacy">
                Images are read on this Mac. Submitted text goes to ASI:One when
                connected. Remove private details first.
              </small>
              <div className="split watch">
                <h2>Market watch</h2>
                <div className="seg">
                  {["All", "Crypto", "Predictions"].map((t) => (
                    <button
                      key={t}
                      onClick={() => setFilter(t)}
                      className={filter === t ? "on" : ""}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              </div>
              <div className="panel markettable">
                <div className="marketrow th">
                  <span>Market</span>
                  <span>Last close</span>
                  <span>24h change</span>
                  <span>48h trend</span>
                  <span />
                </div>
                {!markets.length && (
                  <p className="pad">Loading market history…</p>
                )}
                {markets
                  .filter(
                    (m) =>
                      filter === "All" ||
                      isEvent(m.id) === (filter === "Predictions"),
                  )
                  .map((m) => (
                    <button
                      className="marketrow"
                      key={m.id}
                      onClick={() =>
                        choose(templates.find((t) => t.market === m.id)!)
                      }
                      title={"Start a strategy · " + time(m.asof)}
                    >
                      <span className="row">
                        <Token id={m.id} />
                        <span className="marketname">
                          {m.title}
                          <small>
                            {isEvent(m.id) ? "YES" : m.id + " / USDC"}
                            {m.source !== "testnet"
                              ? " · " + source(m.source) + " · " + time(m.asof)
                              : ""}
                          </small>
                        </span>
                      </span>
                      <b>{price(m.id, m.price)}</b>
                      <span className={color(m.change || 0)}>
                        {m.change === null ? "—" : pct(m.change)}
                      </span>
                      <Spark points={m.series} down={(m.change || 0) < 0} />
                      <ArrowUpRight size={17} />
                    </button>
                  ))}
              </div>
              <div className="foot">
                <Clock3 size={13} />
                Completed hourly prices · 1024EX testnet{" "}
                <button
                  onClick={() => task("Updating market data…", quotes)}
                  aria-label="Refresh prices"
                >
                  <RefreshCcw size={14} />
                </button>
              </div>
            </>
          )}
          {page === 1 && (
            <>
              {tabs}
              <h2 className="title">Research your idea</h2>
              {rule.kind ? (
                <>
                  <div className="panel revision">
                    <textarea
                      aria-label="Refine idea"
                      maxLength={12000}
                      value={idea}
                      placeholder="Add a detail or change your hunch…"
                      onChange={(e) => setIdea(e.target.value)}
                    />
                    <button className="secondary" onClick={research}>
                      Rethink <ArrowRight size={15} />
                    </button>
                  </div>
                  <Research
                    r={rule}
                    study={study}
                    changed={changed}
                    setRule={setRule}
                    review={review}
                    run={() => test()}
                    request={api}
                  />
                </>
              ) : (
                <div className="columns">
                  <div>
                    <div className="panel pad">
                      <h3>
                        <Sparkles size={18} /> Your theory
                      </h3>
                      <textarea
                        className="refine"
                        aria-label="Refine idea"
                        value={idea}
                        placeholder="Describe a strategy or enter the rules on the right."
                        maxLength={12000}
                        onChange={(e) => setIdea(e.target.value)}
                      />
                      <button
                        className="secondary"
                        disabled={idea.trim().length < 3}
                        onClick={() => research()}
                      >
                        Analyze idea <ArrowRight size={15} />
                      </button>
                    </div>
                    <div className="panel pad">
                      <h3>
                        <Activity size={17} /> Market evidence
                      </h3>
                      {study && !changed ? (
                        <>
                          <p>{study.summary}</p>
                          <strong className="big">
                            {study.matches} <small>matching hours</small>
                          </strong>
                          <p>
                            Found across {study.observations} complete lookback
                            windows. Signals can overlap. These are potential
                            entries before position limits.
                          </p>
                          <small>
                            {study.provider} · {source(study.source)} ·{" "}
                            {time(study.asof)}
                          </small>
                        </>
                      ) : (
                        <p>
                          {changed
                            ? "Rule edited. Run a backtest to update your results."
                            : "Analyze your idea to count historical signals."}
                        </p>
                      )}
                      {selected && (
                        <p>
                          <a
                            href={selected.url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Inspect source prices ↗
                          </a>
                        </p>
                      )}
                    </div>
                  </div>
                  <div>
                    {editor}
                    <p className="muted">
                      Check the suggested rules before testing. Hunch fills in
                      missing values. For event studies and daily patterns,
                      start with a new hunch.
                    </p>
                  </div>
                </div>
              )}
            </>
          )}
          {page === 2 && (
            <>
              {result ? (
                <>
                  {tabs}
                  <div className="split">
                    <h2 className="title">{result.rule.name}</h2>
                    <div className="row">
                      <button
                        className="secondary"
                        onClick={() => edit(result.rule)}
                      >
                        <Settings2 size={16} />
                        Edit rule
                      </button>
                      <button
                        className="primary"
                        disabled={!!result.insight && !result.insight.watch}
                        onClick={() => setDialog("deploy")}
                      >
                        Deploy agent <ArrowRight size={16} />
                      </button>
                    </div>
                  </div>
                  <p>{result.summary}</p>
                  {result.insight && !result.insight.watch && (
                    <p className="prompt">
                      Replay only · This source has no live signal feed for a
                      paper agent.
                    </p>
                  )}
                  <div className="split section">
                    <div className="row">
                      <Token id={result.rule.market} />
                      {label(result.rule.market)} · {source(result.source)}
                    </div>
                    <div className="seg">
                      {["all", "early", "late"].map((p, i) => (
                        <button
                          key={p}
                          className={result.period === p ? "on" : ""}
                          onClick={() => test(result.rule, p)}
                        >
                          {["All", "First 80%", "Final 20%"][i]}
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="panel pad">
                    <div className="metrics">
                      {[
                        "Ending value",
                        "Net return",
                        "Win rate",
                        "Max drawdown",
                        "Closed trades",
                      ].map((t, i) => (
                        <div key={t}>
                          <small>{t}</small>
                          <strong className={i === 1 ? color(result.pnl) : ""}>
                            {
                              [
                                money(result.end),
                                pct(result.pnl / 10),
                                result.win === null
                                  ? "—"
                                  : result.win.toFixed(1) + "%",
                                result.drawdown.toFixed(2) + "%",
                                result.trades.length,
                              ][i]
                            }
                          </strong>
                        </div>
                      ))}
                    </div>
                    <Curve data={result.curve} />
                    <div className="split">
                      <small>{time(result.curve[0].time)}</small>
                      <small>{time(result.asof)}</small>
                    </div>
                    {previous && (
                      <p className="comparison">
                        Previous test · {previous.rule.name} ({previous.period}){" "}
                        {delta(previous.pnl)} &nbsp; / &nbsp; This test{" "}
                        {delta(result.pnl)}
                      </p>
                    )}
                    <p className="muted">
                      $1,000 simulated start · 0.10% assumed cost per side.
                      {result.insight
                        ? "Enter one daily close after the signal. Hold for the selected number of sessions. Dividends and borrow costs are omitted. Short losses are capped at the allocation. "
                        : "Signals at close, entry at next hourly close, exit at the first available close after the hold. "}
                      {result.open
                        ? "One open position marked to market. "
                        : ""}
                      {result.skipped} entries skipped for gaps. No spread,
                      funding or depth model. Past simulations cannot guarantee
                      returns. Chart by{" "}
                      <a
                        href="https://www.tradingview.com/"
                        target="_blank"
                        rel="noreferrer"
                      >
                        TradingView
                      </a>
                      .
                    </p>
                  </div>
                  {result.insight && (
                    <Evidence info={result.insight} count={result.matches} />
                  )}
                  <div className="split section">
                    <h2>Trade log</h2>
                    <div className="row">
                      <button
                        className="secondary"
                        onClick={() => {
                          setFrame(0);
                          setPlaying(true);
                          setDialog("replay");
                        }}
                      >
                        <CirclePlay size={16} />
                        Watch replay
                      </button>
                      <button
                        className="secondary"
                        onClick={() => setDialog("list")}
                      >
                        <ShoppingBag size={15} />
                        List strategy
                      </button>
                    </div>
                  </div>
                  <div className="panel tablewrap">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Entered",
                            "Entry price",
                            "Exited",
                            "Exit price",
                            "Net P&L",
                          ].map((k) => (
                            <th key={k}>{k}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {result.trades
                          .slice(0, expanded ? undefined : 6)
                          .map((t) => (
                            <tr key={t.entry}>
                              <td>{time(t.entry)}</td>
                              <td>{price(result.rule.market, t.buy)}</td>
                              <td>{time(t.exit)}</td>
                              <td>{price(result.rule.market, t.sell)}</td>
                              <td className={color(t.pnl)}>{delta(t.pnl)}</td>
                            </tr>
                          ))}
                      </tbody>
                    </table>
                    {!result.trades.length && (
                      <p className="pad">
                        No completed trades in this period. Check the signal
                        dates and hold length.
                      </p>
                    )}
                    {result.trades.length > 6 && (
                      <button
                        className="full"
                        onClick={() => setExpanded(!expanded)}
                      >
                        {expanded
                          ? "Show fewer"
                          : "Show all " + result.trades.length + " trades"}
                      </button>
                    )}
                  </div>
                </>
              ) : (
                <>
                  <h2 className="title">Backtests</h2>
                  {!state.runs.length && (
                    <div className="panel pad">
                      <p>
                        Test a theory to see its simulated returns and
                        individual trades.
                      </p>
                      <button className="primary" onClick={reset}>
                        Create strategy
                      </button>
                    </div>
                  )}
                </>
              )}
              {!!state.runs.length && (
                <>
                  <h2 className="section">Saved runs</h2>
                  <div className="panel">
                    {state.runs.slice(0, 20).map((r) => (
                      <button
                        key={r.id}
                        className="run split"
                        title="Re-run with latest data"
                        onClick={() => test(r.rule, r.period)}
                      >
                        <span>
                          {r.rule.name}
                          <small>
                            {time(r.created)} · {r.period} · {r.count} trades
                          </small>
                        </span>
                        <span className="row">
                          {delta(r.pnl)} <RefreshCcw size={14} />
                        </span>
                      </button>
                    ))}
                  </div>
                </>
              )}
            </>
          )}
          {page === 3 && (
            <>
              <div className="split">
                <h2 className="title">My agents</h2>
                <button className="primary" onClick={reset}>
                  <Plus size={16} />
                  New strategy
                </button>
              </div>
              <p>
                Each agent starts with its own $1,000 paper account. The local
                server checks hourly and daily strategies while it runs.
              </p>
              {!state.agents.length && (
                <div className="panel pad">
                  <h3>No agents deployed yet</h3>
                  <p>
                    Run a backtest and select Deploy agent to start monitoring a
                    strategy.
                  </p>
                  <button className="secondary" onClick={() => go(2)}>
                    View backtests
                  </button>
                </div>
              )}
              {state.agents.map((a) => (
                <div key={a.id} className="panel pad">
                  <div className="split">
                    <h3>
                      <Token id={a.rule.market} />
                      {a.rule.name}
                    </h3>
                    <span className="paper">{a.state}</span>
                  </div>
                  <p>
                    {sentence(a.rule)} · {a.rule.size}% allocation
                  </p>
                  <strong className="big">{money(a.equity)}</strong>
                  <p>
                    {a.note} · {time(a.last)}
                  </p>
                  <div className="row">
                    <button
                      className="secondary"
                      onClick={() =>
                        setInspected(a.id === inspected ? "" : a.id)
                      }
                    >
                      <History size={15} />
                      Activity
                    </button>
                    {a.state !== "stopped" &&
                      [a.state === "running" ? "pause" : "resume", "stop"].map(
                        (action) => (
                          <button
                            key={action}
                            className="secondary"
                            onClick={() =>
                              task("Updating monitor…", async () => {
                                await api("agents/" + a.id + "/" + action, {});
                                await refresh();
                              })
                            }
                          >
                            {action === "pause" ? (
                              <CirclePause size={15} />
                            ) : action === "stop" ? (
                              <CircleStop size={15} />
                            ) : (
                              <CirclePlay size={15} />
                            )}
                            {action}
                          </button>
                        ),
                      )}
                    <button className="secondary" onClick={() => edit(a.rule)}>
                      Edit as copy
                    </button>
                  </div>
                  {inspected === a.id && (
                    <div>
                      <p>
                        Started {time(a.created)} · {a.events.length} simulated
                        orders
                      </p>
                      {a.events.map((e) => (
                        <p key={e.time}>
                          {time(e.time)} · {e.side} at{" "}
                          {price(a.rule.market, e.price)} · {e.reason}
                        </p>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </>
          )}
          {page === 4 && (
            <>
              <h2 className="title">Strategy marketplace</h2>
              <p>
                Explore built-in examples and your local listings. Test a rule
                before using it. Event purchases and sales happen on{" "}
                <a
                  href="https://hackathons.crewbasecollective.com/marketplace"
                  target="_blank"
                  rel="noreferrer"
                >
                  Crewbase ↗
                </a>
                .
              </p>
              <div className="cards">
                {[
                  ...state.listings,
                  ...templates.map((r, i) => ({
                    rule: r,
                    id: "preset" + i,
                    created: 0,
                    credits: 0,
                  })),
                ].map((l) => (
                  <div key={l.id} className="panel pad">
                    <div className="split">
                      <Token id={l.rule.market} />
                      <small>
                        {l.created
                          ? "Local listing · " + l.credits + " credits"
                          : "Template · Free"}
                      </small>
                    </div>
                    <h3>{l.rule.name}</h3>
                    <p>
                      {label(l.rule.market)} · {sentence(l.rule)}
                    </p>
                    <div className="row">
                      <button
                        className="secondary"
                        onClick={() => test(l.rule, "all")}
                      >
                        Backtest
                      </button>
                      <button
                        className="secondary"
                        onClick={() => edit(l.rule)}
                      >
                        Customize
                      </button>
                      <button
                        className="icon"
                        title="Copy strategy JSON"
                        onClick={async () => {
                          await navigator.clipboard.writeText(
                            JSON.stringify(l.rule),
                          );
                          setInspected(l.id);
                        }}
                      >
                        {inspected === l.id ? (
                          <Check size={16} />
                        ) : (
                          <Copy size={16} />
                        )}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </main>
      {dialog && (
        <div className="modalbg" onClick={() => setDialog("")}>
          <div
            className="modal panel pad"
            role="dialog"
            aria-modal="true"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              aria-label="Close"
              className="close"
              onClick={() => setDialog("")}
            >
              <X size={19} />
            </button>
            {dialog === "chat" && (
              <>
                <h2>Private agent chat</h2>
                <p className="muted">
                  Three local uAgents · ASI:One processes new ideas. This chat
                  has its own paper account, separate from My agents.
                </p>
                <div className="conversation">
                  {!chat.length && (
                    <p>
                      Describe a strategy. The researcher will pass it to the
                      backtester. You decide whether to start a paper agent.
                    </p>
                  )}
                  {chat.map((line, i) => (
                    <div className="line" key={i}>
                      <small>{line.role}</small>
                      {line.text}
                    </div>
                  ))}
                  <div ref={chatEnd} />
                </div>
                <div className="examples chatquick">
                  {[
                    "Example",
                    "deploy",
                    "status",
                    "pause",
                    "resume",
                    "stop",
                  ].map((t) => (
                    <button
                      key={t}
                      onClick={() => send(t === "Example" ? sentence(seed) : t)}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                <form
                  className="chatinput"
                  onSubmit={(e) => {
                    e.preventDefault();
                    send(message);
                  }}
                >
                  <input
                    maxLength={800}
                    aria-label="Agent message"
                    placeholder="Give the agents an idea…"
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                  />
                  <button className="primary" disabled={!message.trim()}>
                    Send
                  </button>
                </form>
              </>
            )}
            {dialog === "replay" && result && (
              <>
                <h2>Historical replay</h2>
                <p>
                  {result.rule.name} · {source(result.source)}
                </p>
                <div className="split">
                  <strong className="big">
                    {money(result.curve[frame].value)}
                  </strong>
                  <small>{time(result.curve[frame].time)}</small>
                </div>
                <Spark
                  points={result.curve.slice(0, frame + 1).map((p) => p.value)}
                  down={result.curve[frame].value < 1000}
                />
                <input
                  type="range"
                  aria-label="Replay progress"
                  value={frame}
                  min="0"
                  max={result.curve.length - 1}
                  onChange={(e) => {
                    setPlaying(false);
                    setFrame(+e.target.value);
                  }}
                />
                <div className="split">
                  <button
                    className="secondary"
                    onClick={() => {
                      if (frame === result.curve.length - 1) setFrame(0);
                      setPlaying(!playing);
                    }}
                  >
                    {playing
                      ? "Pause"
                      : frame === result.curve.length - 1
                        ? "Restart"
                        : "Play"}
                  </button>
                  <small>
                    {frame + 1} of {result.curve.length} records
                  </small>
                </div>
                <p className="muted">
                  Latest completed trades · virtual dollars
                </p>
                {result.trades
                  .filter((t) => t.exit <= result.curve[frame].time)
                  .slice(0, 3)
                  .map((t) => (
                    <div className="split ticket" key={t.exit}>
                      <small>{time(t.exit)}</small>
                      <span>
                        {price(result.rule.market, t.buy)} →{" "}
                        {price(result.rule.market, t.sell)}
                      </span>
                      <b className={color(t.pnl)}>{delta(t.pnl)}</b>
                    </div>
                  ))}
              </>
            )}
            {dialog === "help" && (
              <>
                <h2>How Hunch works</h2>
                <p>
                  1. Share a hunch, paste a screenshot or draw a pattern. Review
                  the trigger, market, direction and timing Hunch inferred.
                </p>
                <p>
                  2. Review the numbers and run a historical simulation. Compare
                  another rule or test it on the later sample.
                </p>
                <p>
                  3. Deploy a strategy with a current feed locally. The agent
                  waits for a signal and simulates entry on the following close.
                  It uses no wallet. Pause freezes the account, stop archives
                  it.
                </p>
              </>
            )}
            {dialog === "connections" && (
              <>
                <h2>Connections</h2>
                <p>
                  Daily studies use Yahoo Finance prices, Federal Reserve
                  announcements and optional archive or headline searches.
                  Hourly examples use 1024EX testnet.
                </p>
                <p>
                  ASI:One · {state.asi ? "Key configured" : "Local rules only"}
                </p>
                <p>
                  Agentverse · {state.av ? "Key configured" : "No API key"} ·
                  Registration managed separately.
                </p>
                {markets.map((m) => (
                  <p key={m.id}>
                    <a href={m.url} target="_blank" rel="noreferrer">
                      {label(m.id)} ↗
                    </a>{" "}
                    · {source(m.source)} · {time(m.asof)}
                  </p>
                ))}
                <small>
                  Stale or saved quotes are available for backtests only.
                </small>
              </>
            )}
            {dialog === "deploy" && result && (
              <>
                <h2>Deploy paper agent</h2>
                <p>{result.summary}</p>
                <p>
                  New $1,000 virtual account. The local API must stay running.
                  Entry uses the next {result.insight ? "daily" : "hourly"}{" "}
                  close after a signal. No exchange orders are sent.
                </p>
                {!result.insight && result.source !== "testnet" && (
                  <p className="neg">
                    This market has no fresh data. The agent will wait.
                  </p>
                )}
                <button
                  className="primary full"
                  onClick={() =>
                    task("Starting paper account…", async () => {
                      const a = await api("agents", result.rule);
                      await refresh();
                      setDialog("");
                      setInspected(a.id);
                      go(3);
                    })
                  }
                >
                  Start paper trading
                </button>
              </>
            )}
            {dialog === "list" && result && (
              <>
                <h2>List in this workspace</h2>
                <p>
                  {result.rule.name} · This creates a local listing. No
                  marketplace credits are transferred.
                </p>
                <label>
                  Suggested event credits
                  <input
                    type="number"
                    min="0"
                    max="100"
                    value={credits}
                    onChange={(e) => setCredits(+e.target.value)}
                  />
                </label>
                <button
                  disabled={
                    credits < 0 || credits > 100 || !Number.isInteger(credits)
                  }
                  className="primary full"
                  onClick={() =>
                    task("Saving…", async () => {
                      await api("listings", { rule: result.rule, credits });
                      await refresh();
                      setDialog("");
                      go(4);
                    })
                  }
                >
                  Save listing
                </button>
              </>
            )}
          </div>
        </div>
      )}
      {busy && (
        <div className="busy" role="status">
          <span>
            <LoaderCircle size={18} />
            {busy}
          </span>
        </div>
      )}
    </div>
  );
}
