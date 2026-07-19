import React from "react";

type Candle = { t: number; o: number; h: number; l: number; c: number; v: number };

export function CandlestickChart({ candles, vwap }: { candles: Candle[]; vwap?: number[] }) {
  const W = 900;
  const H = 280;
  const pad = 10;
  if (!candles || candles.length === 0) {
    return <div className="text-xs text-slate-500">No data</div>;
  }
  const highs = candles.map((c) => c.h);
  const lows = candles.map((c) => c.l);
  const min = Math.min(...lows);
  const max = Math.max(...highs);
  const range = max - min || 1;
  const y = (p: number) => pad + (1 - (p - min) / range) * (H - 2 * pad);
  const n = candles.length;
  const step = W / n;
  const bw = Math.max(1.5, step * 0.6);

  const vwapPath = vwap
    ? vwap
        .map((v, i) => `${i === 0 ? "M" : "L"}${(i + 0.5) * step},${y(v)}`)
        .join(" ")
    : "";

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" preserveAspectRatio="none" style={{ height: 280 }}>
      {candles.map((c, i) => {
        const x = (i + 0.5) * step;
        const up = c.c >= c.o;
        const color = up ? "#16b765" : "#f87171";
        return (
          <g key={i}>
            <line x1={x} x2={x} y1={y(c.h)} y2={y(c.l)} stroke={color} strokeWidth={1} />
            <rect
              x={x - bw / 2}
              y={y(Math.max(c.o, c.c))}
              width={bw}
              height={Math.max(1, Math.abs(y(c.o) - y(c.c)))}
              fill={color}
            />
          </g>
        );
      })}
      {vwapPath && <path d={vwapPath} fill="none" stroke="#60a5fa" strokeWidth={1.5} strokeDasharray="4 3" />}
    </svg>
  );
}
