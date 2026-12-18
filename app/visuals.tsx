"use client";
import { useEffect, useRef } from "react";
import {
  AreaSeries,
  ColorType,
  createChart,
  LineStyle,
} from "lightweight-charts";
import type { UTCTimestamp } from "lightweight-charts";
import { Bitcoin, ChartNoAxesCombined, Orbit } from "lucide-react";

export function Mark() {
  return (
    <svg
      width="34"
      height="34"
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
    >
      <path
        fill="#92f5c2"
        d="M8 6h7l-2.8 12.3 12.2-9.7L25 6h7l-5.5 24h-7l2.9-12.6-12.2 9.7L9.5 30h-7z"
      />
    </svg>
  );
}

export function Token({ id }: { id: string }) {
  return (
    <span className={"token t" + id}>
      {id === "BTC" ? (
        <Bitcoin size={21} strokeWidth={2.6} />
      ) : id === "ETH" ? (
        <svg width="18" height="24" viewBox="0 0 20 30">
          <path fill="white" d="M10 0 1 15l9 5 9-5zm0 22-9-5 9 13 9-13z" />
          <path fill="#949de4" d="m10 0 9 15-9 5zm0 22 9-5-9 13z" />
        </svg>
      ) : id === "SOL" ? (
        <svg width="21" viewBox="0 0 25 22">
          <defs>
            <linearGradient id="sol" x2=".4" y2="1">
              <stop stopColor="#41fccc" />
              <stop offset="1" stopColor="#b479fc" />
            </linearGradient>
          </defs>
          <path
            fill="url(#sol)"
            d="M5 2h19l-4 4H1zm-4 7h19l4 4H5zm4 7h19l-4 4H1z"
          />
        </svg>
      ) : id === "990191699" ? (
        <Orbit size={17} />
      ) : (
        <ChartNoAxesCombined size={17} />
      )}
    </span>
  );
}

export function Terrain() {
  const g = (x: number, c: number, w: number) =>
    Math.exp(-Math.pow((x - c) / w, 2));
  return (
    <svg
      className="terrain"
      viewBox="0 0 580 210"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="wave">
          <stop stopColor="#62d5ac" stopOpacity="0" />
          <stop offset=".27" stopColor="#5ed3af" stopOpacity=".4" />
          <stop offset=".68" stopColor="#92ffcf" />
          <stop offset="1" stopColor="#64cfbb" stopOpacity=".1" />
        </linearGradient>
      </defs>
      {Array.from({ length: 39 }, (_, k) => {
        const d = Array.from({ length: 146 }, (_, j) => {
          const x = j * 4,
            f = k / 38;
          const y =
            129 +
            f * 57 -
            36 * g(x, 165 + f * 95, 57) -
            94 * g(x, 352 + f * 105, 47 + 50 * f) * (1 - 0.57 * f) -
            38 * g(x, 513 - f * 125, 59) +
            12 * Math.sin(x / 43 + f * 5) +
            5 * Math.cos(x / 25 + f * 6);
          return (j ? "L" : "M") + x + " " + y.toFixed(1);
        }).join(" ");
        return (
          <path
            key={k}
            d={d}
            fill="none"
            stroke="url(#wave)"
            strokeWidth=".95"
            opacity={0.78 - k * 0.017}
          />
        );
      })}
    </svg>
  );
}
export function Spark({ points, down }: { points: number[]; down: boolean }) {
  const low = Math.min(...points),
    diff = Math.max(...points) - low || 1;
  return (
    <svg
      className="spark"
      viewBox="0 0 128 36"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <polyline
        points={points
          .map(
            (x, i) =>
              (i * 128) / (points.length - 1 || 1) +
              "," +
              (32 - ((x - low) * 28) / diff),
          )
          .join(" ")}
        fill="none"
        stroke={down ? "#fd8c90" : "#7de5b3"}
        strokeWidth="1.7"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}
export function Curve({ data }: { data: { time: number; value: number }[] }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const chart = createChart(ref.current, {
      height: 240,
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "#9b9eab",
        fontFamily: "Inter Variable, sans-serif",
        fontSize: 11,
      },
      grid: { vertLines: { visible: false }, horzLines: { color: "#292d34" } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false, timeVisible: true },
      handleScroll: false,
      handleScale: false,
    });
    const gain = data[data.length - 1].value >= 1000;
    const series = chart.addSeries(AreaSeries, {
      lineColor: gain ? "#83f2b9" : "#ff969d",
      topColor: gain ? "#83f2b936" : "#ff969d33",
      bottomColor: "transparent",
      lineWidth: 2,
      priceLineVisible: false,
    });
    series.setData(data.map((p) => ({ ...p, time: p.time as UTCTimestamp })));
    series.createPriceLine({
      price: 1000,
      color: "#878a95",
      lineStyle: LineStyle.Dashed,
      lineWidth: 1,
      axisLabelVisible: false,
    });
    chart.timeScale().fitContent();
    return () => chart.remove();
  }, [data]);
  return <div className="curve" ref={ref} />;
}
