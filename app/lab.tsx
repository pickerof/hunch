"use client";
import { useState, useRef, useEffect } from "react";
import {
  ArrowRight,
  Search,
  Paperclip,
  PenLine,
  X,
  ScanText,
  Lightbulb,
  BookOpen,
  Activity,
  SlidersHorizontal,
  Check,
} from "lucide-react";

export type Idea = {
  market: string;
  name: string;
  direction: "rise" | "drop";
  threshold: number;
  window: number;
  hold: number;
  size: number;
  kind?: string;
  side?: "long" | "short";
  driver?: string;
  weekday?: number;
  thesis?: string;
  risk?: string;
  question?: string;
  phrase?: string;
  query?: string;
  pattern?: number[];
  dates?: string[];
};
type Item = { text: string; day: string; url: string };
export type Insight = {
  start: string;
  end: string;
  watch: boolean;
  count: number;
  note: string;
  links: { text: string; url: string }[];
  examples: Item[];
  average: number | null;
  ordinary: number | null;
  median: number | null;
  worst: number | null;
  verdict: string;
};
type Study = {
  rule: Idea;
  provider: string;
  summary: string;
  needs?: string;
  matches: number;
  insight?: Insight;
};
const options: Record<string, string> = {
  question: "Define the event",
  dates: "Confirmed event dates",
  headlines: "All keywords in a headline",
  fed_cut: "Fed cuts rates",
  fed_hike: "Fed raises rates",
  move: "Price movement",
  streak: "Consecutive moves",
  weekday: "Day of the week",
  posts: "Trump tweets · 2017–21",
  shape: "Drawn pattern",
};
const days = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];
export function description(r: Idea) {
  const trigger =
    r.kind === "move" || r.kind === "streak"
      ? (r.driver || r.market) +
        " " +
        (r.kind === "move"
          ? r.threshold + "% " + r.direction + " over " + r.window + " sessions"
          : r.direction + " for " + r.window + " sessions")
      : r.kind === "weekday"
        ? days[r.weekday || 0]
        : r.kind === "posts"
          ? "Trump tweets “" + r.phrase + "”"
          : r.kind === "headlines"
            ? "Headlines matching “" + r.query + "”"
            : options[r.kind || ""] || "";
  return (
    trigger +
    " · " +
    (r.side === "short" ? "Short " : "Buy ") +
    r.market +
    " at the next close, exit " +
    r.hold +
    " sessions later."
  );
}
function Line({ values }: { values: number[] }) {
  const min = Math.min(...values),
    scale = Math.max(...values) - min || 1;
  return (
    <svg
      viewBox="0 0 400 104"
      preserveAspectRatio="none"
      aria-label="Price pattern"
      className="sketchLine"
    >
      <polyline
        points={values
          .map((v, i) =>
            [
              (400 * i) / (values.length - 1),
              97 - (90 * (v - min)) / scale,
            ].join(","),
          )
          .join(" ")}
        fill="none"
        stroke="#96f2c4"
        strokeWidth="2.8"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}
export function extractDates(s: string) {
  return [...new Set(s.match(/\b(?:19|20)\d\d-\d\d-\d\d\b/g) || [])]
    .filter(
      (d) =>
        Number.isFinite(Date.parse(d)) &&
        new Date(d).toISOString().startsWith(d),
    )
    .sort()
    .slice(0, 800);
}
type AttachProps = {
  pattern: number[];
  setPattern: (a: number[]) => void;
  append: (a: string) => void;
  dates: string[];
  setDates: (a: string[]) => void;
  idea: string;
  setError: (s: string) => void;
};
export function Capture({
  pattern,
  setPattern,
  append,
  idea,
  dates,
  setDates,
  setError,
}: AttachProps) {
  const [img, setImg] = useState(""),
    [drawing, draw] = useState(false),
    [loading, setLoading] = useState(false),
    [stroke, setStroke] = useState<number[][]>([]),
    [note, setNote] = useState("");
  const control = useRef<HTMLInputElement>(null),
    pts = useRef<number[][]>([]),
    version = useRef(0);
  async function read(file: File) {
    const v = ++version.current;
    setError("");
    setNote("");
    setLoading(true);
    try {
      if (file.size > 16000000)
        throw Error("Choose an image smaller than 16 MB or paste the text.");
      if (!file.type.startsWith("image/")) {
        const text = await file.text();
        if (v !== version.current) return;
        if (!/\.(txt|csv|md)$/i.test(file.name))
          throw Error("Use a text file, CSV or screenshot.");
        const ds = extractDates(text);
        if (ds.length && /\.csv$/i.test(file.name)) {
          setDates(ds);
          setNote(
            "Imported " +
              ds.length +
              " unique dates. Review them as events before testing.",
          );
        } else append(text.slice(0, 12000));
        return;
      }
      const bmp = await createImageBitmap(file);
      const c = document.createElement("canvas");
      const scale = Math.min(1, 1900 / Math.max(bmp.width, bmp.height));
      c.width = bmp.width * scale;
      c.height = bmp.height * scale;
      const ctx = c.getContext("2d")!;
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, c.width, c.height);
      ctx.drawImage(bmp, 0, 0, c.width, c.height);
      bmp.close();
      if (v !== version.current) return;
      setImg(c.toDataURL("image/jpeg", 0.86));
      setPattern([]);
      draw(false);
      const data = await new Promise<Blob | null>((done) =>
        c.toBlob(done, "image/jpeg", 0.86),
      );
      const res = await fetch("/api/read-image", {
        method: "POST",
        headers: { "X-Hunch": "studio" },
        body: data,
      });
      const out = await res.json();
      if (v !== version.current) return;
      if (!res.ok) throw Error(out.detail);
      if (out.text.trim()) append(out.text);
      setNote(
        out.text.trim()
          ? "Text added above. Edit it before research or trace a line below."
          : "No text found. Trace the chart or type what you see.",
      );
    } catch (e) {
      if (v === version.current)
        setError(
          e instanceof Error ? e.message : "Paste the text or draw the shape.",
        );
    } finally {
      if (v === version.current) setLoading(false);
    }
  }
  useEffect(() => {
    function pasted(e: ClipboardEvent) {
      const f = e.clipboardData?.files[0];
      if (f) {
        e.preventDefault();
        read(f);
      }
    }
    window.addEventListener("paste", pasted);
    return () => window.removeEventListener("paste", pasted);
  });
  function point(e: React.PointerEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width)),
      y = Math.min(1, Math.max(0, 1 - (e.clientY - rect.top) / rect.height));
    if (!pts.current.length || x > pts.current[pts.current.length - 1][0])
      pts.current.push([x, y]);
    setStroke([...pts.current]);
  }
  function finish() {
    const p = pts.current;
    setStroke([]);
    pts.current = [];
    if (p.length < 2 || p[p.length - 1][0] - p[0][0] < 0.12) {
      setNote("Draw a longer line from left to right.");
      return;
    }
    const v = Array.from({ length: 40 }, (_, i) => {
      const x = p[0][0] + ((p[p.length - 1][0] - p[0][0]) * i) / 39;
      const j = p.findIndex((row) => row[0] >= x);
      if (j < 0) return p[p.length - 1][1];
      if (!j) return p[0][1];
      return (
        p[j - 1][1] +
        ((p[j][1] - p[j - 1][1]) * (x - p[j - 1][0])) / (p[j][0] - p[j - 1][0])
      );
    });
    if (Math.max(...v) - Math.min(...v) < 0.025) {
      setNote("Add a rise or dip so the shape can be compared.");
      return;
    }
    setPattern(v);
    setNote(
      "Pattern captured. Hunch tests what happens after this shape. Draw again to replace it.",
    );
  }
  const found = extractDates(idea);
  return (
    <>
      <div className="inputTools">
        <input
          ref={control}
          hidden
          style={{ display: "none" }}
          type="file"
          accept="image/*,.csv,.txt,.md"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) read(f);
            e.target.value = "";
          }}
        />
        <button disabled={loading} onClick={() => control.current?.click()}>
          <Paperclip size={16} />
          Attach
        </button>
        <button className={drawing ? "pos" : ""} onClick={() => draw(!drawing)}>
          <PenLine size={16} />
          {drawing ? "Hide pad" : img ? "Trace chart" : "Draw"}
        </button>
        {found.length > 0 && !dates.length && (
          <button onClick={() => setDates(found)}>
            Use {found.length} pasted dates
          </button>
        )}
        {!!dates.length && (
          <button onClick={() => setDates([])}>
            {dates.length} event dates <X size={14} />
          </button>
        )}
        {loading ? (
          <span>
            <ScanText size={14} /> Reading locally…
          </span>
        ) : (
          <span>Paste text or a screenshot · ⌘V</span>
        )}
      </div>
      {(img || pattern.length > 0 || drawing || note) && (
        <div className="capture">
          <div className="split">
            <small>
              {drawing
                ? "Draw past prices from left to right"
                : img
                  ? "Screenshot · local preview"
                  : "Your input"}
            </small>
            <button
              aria-label="Clear attachment"
              onClick={() => {
                version.current++;
                setLoading(false);
                setImg("");
                setPattern([]);
                draw(false);
                setNote("");
                setStroke([]);
              }}
            >
              <X size={16} />
            </button>
          </div>
          {drawing ? (
            <div
              className="canvasWrap"
              style={img ? { backgroundImage: "url(" + img + ")" } : {}}
            >
              <svg
                aria-label="Draw past price pattern"
                viewBox="0 0 400 104"
                preserveAspectRatio="none"
                onPointerDown={(e) => {
                  e.currentTarget.setPointerCapture(e.pointerId);
                  pts.current = [];
                  setPattern([]);
                  point(e);
                }}
                onPointerMove={(e) => {
                  if (e.currentTarget.hasPointerCapture(e.pointerId)) point(e);
                }}
                onPointerUp={(e) => {
                  point(e);
                  finish();
                }}
                onPointerCancel={() => setStroke([])}
              >
                <polyline
                  points={stroke
                    .map(([x, y]) => [400 * x, 104 * (1 - y)].join(","))
                    .join(" ")}
                  stroke="#96f2c4"
                  strokeWidth="3"
                  strokeLinejoin="round"
                  vectorEffect="non-scaling-stroke"
                  fill="none"
                />
              </svg>
              {pattern.length > 0 && <Line values={pattern} />}
            </div>
          ) : pattern.length > 0 ? (
            <Line values={pattern} />
          ) : img ? (
            <img className="sourceImg" alt="Attached screenshot" src={img} />
          ) : null}
          {note && <small>{note}</small>}
        </div>
      )}
    </>
  );
}
const fmt = (n: number | null) =>
  n === null ? "—" : (n > 0 ? "+" : "") + n.toFixed(2) + "%";
export function Evidence({ info, count }: { info: Insight; count: number }) {
  return (
    <div className="panel pad evidence">
      <h3>
        <Activity size={17} /> What happened before
      </h3>
      <p>
        {count} signal days · {info.count} completed trades
        <br />
        {info.start} – {info.end}
      </p>
      <div className="returns">
        {[
          ["Average trade", info.average],
          ["Ordinary entry", info.ordinary],
          ["Median trade", info.median],
          ["Worst trade", info.worst],
        ].map(([label, v]) => (
          <div key={label}>
            <small>{label}</small>
            <strong className={v === null ? "" : Number(v) < 0 ? "neg" : "pos"}>
              {fmt(v as number | null)}
            </strong>
          </div>
        ))}
      </div>
      <p>
        <b>{info.verdict}</b>
      </p>
      <small>
        Returns on the amount traded after 0.10% per side. Ordinary entries use
        every possible start with the same holding time and direction. For
        headlines and posts the comparison spans the first to last matching
        signal. Those windows overlap.
      </small>
      {info.note && <p>{info.note}</p>}
      <div className="inputTools">
        {info.links.map((l) => (
          <a href={l.url} target="_blank" rel="noreferrer" key={l.url}>
            {l.text} ↗
          </a>
        ))}
      </div>
      {info.examples.length > 0 && (
        <details>
          <summary>
            Inspect signal dates ({info.examples.length} most recent)
          </summary>
          <div className="sources">
            {info.examples.map((item) => (
              <div key={item.day}>
                <small>{item.day}</small>
                {item.url ? (
                  <a href={item.url} target="_blank" rel="noreferrer">
                    {item.text} ↗
                  </a>
                ) : (
                  item.text
                )}
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
function EventPicker({
  r,
  change,
  request,
}: {
  r: Idea;
  change: (delta: Partial<Idea>) => void;
  request: (url: string, body: unknown) => Promise<any>;
}) {
  const [results, setResults] = useState<Item[]>([]),
    [message, setMessage] = useState(""),
    [text, setText] = useState((r.dates || []).join("\n"));
  async function search() {
    setResults([]);
    setMessage("Looking for dated reports…");
    try {
      const data = await request("headlines", { query: r.query });
      setResults(data);
      setMessage(
        data.length
          ? "Check the original report. Select only dates that fit your definition."
          : "No results. Try fewer words or paste dates.",
      );
    } catch (e) {
      setMessage((e as Error).message);
    }
  }
  function set(s: string) {
    setText(s);
    change({ dates: extractDates(s), kind: "dates" });
  }
  return (
    <div className="eventPicker wide">
      <b>Find dated evidence</b>
      <p>
        Search terms go to Google News. Publication dates can differ from event
        dates. Search results are incomplete.
      </p>
      <div className="row">
        <input
          aria-label="Headline search"
          maxLength={130}
          value={r.query || ""}
          onChange={(e) => {
            setResults([]);
            change({ query: e.target.value });
          }}
        />
        <button
          className="secondary"
          disabled={(r.query || "").length < 2 || message.startsWith("Looking")}
          onClick={search}
        >
          <Search size={15} />
          Search
        </button>
      </div>
      <button
        className="secondary full"
        onClick={() => change({ kind: "headlines", dates: [] })}
      >
        Test headline mentions instead
      </button>
      {message && <p>{message}</p>}
      <div className="sources">
        {results.map((item, i) => (
          <div key={i}>
            <label>
              <input
                type="checkbox"
                checked={r.dates?.includes(item.day) || false}
                onChange={(e) =>
                  set(
                    (e.target.checked
                      ? [...(r.dates || []), item.day]
                      : r.dates?.filter((d) => d !== item.day) || []
                    ).join("\n"),
                  )
                }
              />
              {item.day}
            </label>
            <a href={item.url} target="_blank" rel="noreferrer">
              {item.text} ↗
            </a>
          </div>
        ))}
      </div>
      <label>
        Paste event dates, dated notes or CSV · YYYY-MM-DD
        <textarea
          className="refine"
          value={text}
          onChange={(e) => set(e.target.value)}
          placeholder={
            "2024-09-18, first announcement\n2024-11-07, second announcement"
          }
        />
      </label>
      <small>
        {r.dates?.length || 0} unique dates · One signal per session
      </small>
    </div>
  );
}
export function Research({
  r,
  study,
  changed,
  setRule,
  review,
  run,
  request,
}: {
  r: Idea;
  study?: Study;
  changed?: boolean;
  setRule: (r: Idea) => void;
  review: () => void;
  run: () => void;
  request: (url: string, body: unknown) => Promise<any>;
}) {
  const change = (d: Partial<Idea>) => setRule({ ...r, ...d });
  const isEvent = ["dates", "question"].includes(r.kind || "");
  const ready = !!study?.insight && !changed;
  const fields: [keyof Idea, string, number, number][] = [];
  if (r.kind === "move") fields.push(["threshold", "Move (%)", 0, 500]);
  if (["move", "streak", "shape"].includes(r.kind || ""))
    fields.push([
      "window",
      "Lookback (sessions)",
      r.kind === "shape" ? 3 : 1,
      90,
    ]);
  fields.push(
    ["hold", "Exit after (sessions)", 1, 90],
    ["size", "Allocation (%)", 1, 100],
  );
  return (
    <div className="columns labGrid">
      <div>
        <div className="panel pad">
          <h3>
            <Lightbulb size={18} /> What I understood
          </h3>
          <p>{r.thesis || r.name}</p>
          {r.pattern?.length && r.kind === "shape" ? (
            <Line values={r.pattern} />
          ) : null}
          <div className="interpret">
            {ready
              ? study?.summary
              : isEvent
                ? "Confirm which events count before calculating returns."
                : description(r)}
          </div>
          {study?.needs && !changed && <p className="prompt">{study.needs}</p>}
          {r.risk && (
            <>
              <h3>
                <BookOpen size={16} /> What could fool us?
              </h3>
              <p>{r.risk}</p>
            </>
          )}
          <small>
            {study?.provider || "Saved plan"} · Check the market, direction and
            timing. Missing details are assumptions you can change.
          </small>
        </div>
        {ready && study?.insight && (
          <Evidence info={study.insight} count={study.matches} />
        )}
      </div>
      <div className="panel editor">
        <h3>
          <SlidersHorizontal size={17} /> What the agent will test
        </h3>
        <div className="fields">
          <label className="wide">
            Test name
            <input
              value={r.name}
              maxLength={64}
              onChange={(e) => change({ name: e.target.value })}
            />
          </label>
          <label>
            Ticker · USD
            <input
              aria-label="Ticker"
              value={r.market}
              maxLength={12}
              onChange={(e) => change({ market: e.target.value.toUpperCase() })}
            />
          </label>
          <label>
            Expected move
            <select
              value={r.side}
              onChange={(e) => change({ side: e.target.value as Idea["side"] })}
            >
              <option value="long">Up · buy</option>
              <option value="short">Down · short</option>
            </select>
          </label>
          <label className="wide">
            Trigger
            <select
              value={r.kind}
              onChange={(e) => change({ kind: e.target.value })}
            >
              {Object.entries(options)
                .filter(([key]) => key !== "shape" || r.pattern?.length)
                .map(([key, v]) => (
                  <option key={key} value={key}>
                    {v}
                  </option>
                ))}
            </select>
          </label>
          {isEvent && (
            <EventPicker
              key={study?.rule.thesis}
              r={r}
              change={change}
              request={request}
            />
          )}
          {r.kind === "headlines" && (
            <label className="wide">
              Required words in a headline
              <input
                maxLength={130}
                placeholder="Trump tariffs"
                value={r.query || ""}
                onChange={(e) => change({ query: e.target.value })}
              />
              <p>
                Check evidence sends these words to Google News. A paper agent
                watches for matching titles. This measures coverage, which may
                differ from your original event.
              </p>
            </label>
          )}
          {r.kind === "posts" && (
            <label className="wide">
              Exact phrase in Trump’s original tweets
              <input
                value={r.phrase || ""}
                maxLength={80}
                onChange={(e) => change({ phrase: e.target.value })}
              />
            </label>
          )}
          {r.kind === "weekday" && (
            <label>
              Signal day
              <select
                value={r.weekday}
                onChange={(e) => change({ weekday: +e.target.value })}
              >
                {days.map((d, i) => (
                  <option key={d} value={i}>
                    {d}
                  </option>
                ))}
              </select>
            </label>
          )}
          {["move", "streak"].includes(r.kind || "") && (
            <>
              <label>
                Signal ticker
                <input
                  placeholder={r.market}
                  value={r.driver || ""}
                  onChange={(e) =>
                    change({ driver: e.target.value.toUpperCase() })
                  }
                />
              </label>
              <label>
                Signal direction
                <select
                  value={r.direction}
                  onChange={(e) =>
                    change({ direction: e.target.value as Idea["direction"] })
                  }
                >
                  <option value="rise">Rise</option>
                  <option value="drop">Drop</option>
                </select>
              </label>
            </>
          )}
          {fields.map(([k, label, min, max]) => (
            <label key={k}>
              {label}
              <input
                type="number"
                min={min}
                max={max}
                step={k === "threshold" ? 0.1 : 1}
                value={r[k] as number}
                onChange={(e) => change({ [k]: +e.target.value })}
              />
            </label>
          ))}
        </div>
        <p className="muted">
          One session is one daily close. For events on closed days, the next
          session becomes the signal. Entry follows one close later.{" "}
          {r.side === "short" &&
            "Short simulations cap losses at your allocation and omit borrowing costs."}
        </p>
        {ready ? (
          <button className="primary full" onClick={run}>
            Run backtest <ArrowRight size={16} />
          </button>
        ) : (
          <button
            className="primary full"
            disabled={
              !r.market ||
              !r.name ||
              (isEvent && !r.dates?.length) ||
              (r.kind === "headlines" && (r.query || "").length < 2) ||
              (r.kind === "posts" && !r.phrase)
            }
            onClick={review}
          >
            <Check size={16} />
            Check evidence
          </button>
        )}
      </div>
    </div>
  );
}
