import React from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Spinner, EmptyState, fmt, pct, cx } from "../components/ui";

export function Memory() {
  const entries = useAsync<any[]>(() => api.get("/memory"), []);
  const summary = useAsync<any>(() => api.get("/memory/summary"), []);
  const logs = useAsync<any[]>(() => api.get("/memory/logs?limit=120"), []);

  const s = summary.data || {};
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Total outcomes" value={fmt(s.total, 0)} />
        <Kpi label="Wins" value={fmt(s.wins, 0)} tone="text-brand-300" />
        <Kpi label="Losses" value={fmt(s.losses, 0)} tone="text-red-300" />
        <Kpi label="Win rate" value={pct(s.win_rate)} hint={`${fmt(s.tp_hits, 0)} TP / ${fmt(s.sl_hits, 0)} SL`} />
      </div>

      <Card title="Memory by signal type" className="overflow-x-auto">
        {entries.loading ? <Center /> : (entries.data || []).length === 0 ? (
          <EmptyState title="Memory is empty" hint="Run a backtest or let the loop forward-test to populate it" />
        ) : (
          <table className="w-full text-sm">
            <thead className="text-left text-[11px] uppercase tracking-wide text-slate-500">
              <tr>
                <th className="py-2 pr-2">Key</th><th className="py-2 pr-2">Type</th><th className="py-2 pr-2">Struct</th>
                <th className="py-2 pr-2">Dir</th><th className="py-2 pr-2">N</th><th className="py-2 pr-2">Win%</th>
                <th className="py-2 pr-2">Avg R</th><th className="py-2 pr-2">Exp</th>
              </tr>
            </thead>
            <tbody>
              {(entries.data || []).map((e) => {
                const wr = e.total ? e.wins / e.total : 0;
                return (
                  <tr key={e.id} className="border-t border-slate-800/60">
                    <td className="py-2 pr-2 font-mono text-[11px] text-slate-500">{e.key}</td>
                    <td className="py-2 pr-2 text-slate-200">{e.signal_type}</td>
                    <td className="py-2 pr-2 text-slate-400">{e.market_structure}</td>
                    <td className="py-2 pr-2"><Badge tone={e.direction === "long" ? "green" : "red"}>{e.direction}</Badge></td>
                    <td className="py-2 pr-2 text-slate-300">{e.total}</td>
                    <td className="py-2 pr-2"><Badge tone={wr >= 0.5 ? "green" : wr >= 0.4 ? "amber" : "red"}>{pct(wr)}</Badge></td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(e.avg_r, 2)}</td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(e.expectancy, 2)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </Card>

      <Card title="Recent outcome log">
        {logs.loading ? <Center /> : (
          <div className="max-h-80 space-y-1 overflow-y-auto">
            {(logs.data || []).map((l) => (
              <div key={l.id} className="flex items-center gap-2 rounded bg-slate-950 px-2 py-1 text-xs">
                <Badge tone={l.outcome === "tp" ? "green" : l.outcome === "sl" ? "red" : "amber"}>{l.outcome}</Badge>
                <span className="text-slate-300">{l.signal_type}</span>
                <span className="text-slate-500">{l.market_structure}/{l.direction}</span>
                <span className="ml-auto text-slate-500">R {fmt(l.r_multiple, 2)}</span>
                <span className="text-slate-600">{new Date(l.created_at).toLocaleTimeString()}</span>
              </div>
            ))}
            {(logs.data || []).length === 0 && <div className="text-xs text-slate-600">No logs yet</div>}
          </div>
        )}
      </Card>
    </div>
  );
}

function Kpi({ label, value, tone, hint }: { label: string; value: React.ReactNode; tone?: string; hint?: string }) {
  return (
    <Card>
      <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
      <div className={cx("mt-1 text-2xl font-bold", tone || "text-slate-100")}>{value}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </Card>
  );
}
function Center() {
  return <div className="grid h-32 place-items-center"><Spinner /></div>;
}
