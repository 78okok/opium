import React, { useEffect, useState } from "react";
import { api } from "../api";
import { Card, Spinner, Badge, fmt, cx } from "../components/ui";
import { CandlestickChart } from "../components/CandlestickChart";

const TFS = ["5m", "15m", "1h", "4h"];

export function Market() {
  const [symbols, setSymbols] = useState<any[]>([]);
  const [symbol, setSymbol] = useState("BTCUSDT");
  const [tf, setTf] = useState("15m");
  const [candles, setCandles] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.marketSymbols().then((s) => {
      setSymbols(s);
      if (s[0]) setSymbol(s[0].symbol);
    });
  }, []);

  useEffect(() => {
    if (!symbol) return;
    setLoading(true);
    api
      .candles(symbol, tf, 200)
      .then(setCandles)
      .finally(() => setLoading(false));
  }, [symbol, tf]);

  const meta = symbols.find((s) => s.symbol === symbol);
  const last = candles?.candles?.[candles.candles.length - 1]?.c;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <select value={symbol} onChange={(e) => setSymbol(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm">
          {symbols.map((s) => (
            <option key={s.symbol} value={s.symbol}>{s.symbol}</option>
          ))}
        </select>
        <div className="flex gap-1">
          {TFS.map((t) => (
            <button key={t} onClick={() => setTf(t)} className={cx("rounded-lg px-3 py-1.5 text-sm", t === tf ? "bg-brand-500 text-white" : "bg-slate-800 text-slate-300")}>
              {t}
            </button>
          ))}
        </div>
        {meta && (
          <div className="ml-auto flex items-center gap-3 text-sm">
            <Badge tone="blue">{meta.regime}</Badge>
            <span className="text-lg font-semibold text-slate-100">{fmt(last, 2)}</span>
          </div>
        )}
      </div>

      <Card>
        {loading ? (
          <div className="grid h-72 place-items-center"><Spinner className="h-8 w-8" /></div>
        ) : (
          <CandlestickChart candles={candles?.candles || []} vwap={candles?.vwap} />
        )}
        <div className="mt-2 flex items-center gap-4 text-[11px] text-slate-500">
          <span><span className="inline-block h-2 w-2 rounded-full bg-brand-500" /> bull</span>
          <span><span className="inline-block h-2 w-2 rounded-full bg-red-400" /> bear</span>
          <span><span className="inline-block h-0.5 w-4 bg-blue-400" /> session VWAP</span>
        </div>
      </Card>
    </div>
  );
}
