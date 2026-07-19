import React from "react";
import { api } from "../api";
import { useAsync, Stat, Card, Badge, Spinner, EmptyState, fmt, pct, scoreTone, cx } from "../components/ui";

export function Dashboard() {
  const { data, loading } = useAsync(() => api.dashboard(), []);

  if (loading) return <Center />;
  if (!data) return <EmptyState title="No data" hint="Engine may be offline" />;

  const c = data.counts || {};
  const eng = data.engine || {};
  const mem = data.memory || {};

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Signals" value={fmt(c.signals, 0)} hint={`${fmt(c.open_signals ?? 0, 0)} open`} />
        <Stat label="Trades" value={fmt(c.trades, 0)} hint={`${fmt(c.open_trades ?? 0, 0)} open`} />
        <Stat label="Backtests" value={fmt(c.backtests, 0)} />
        <Stat label="Memory events" value={fmt(mem.total, 0)} hint={`${pct(mem.win_rate)} win rate`} tone={mem.win_rate >= 0.5 ? "text-brand-300" : "text-amber-300"} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Module Scores (self-tests)" className="lg:col-span-2">
          <div className="space-y-2">
            {(data.scores || []).map((s: any) => (
              <div key={s.module_id} className="flex items-center gap-3">
                <div className="w-10 text-xs font-mono text-slate-400">{s.module_id}</div>
                <div className="flex-1 truncate text-sm text-slate-300">{s.module_name}</div>
                <div className="h-2 w-40 overflow-hidden rounded bg-slate-800">
                  <div className={cx("h-full", s.score >= 9 ? "bg-brand-500" : s.score >= 7 ? "bg-amber-500" : "bg-red-500")} style={{ width: `${s.score * 10}%` }} />
                </div>
                <Badge tone={scoreTone(s.score)}>{s.score.toFixed(1)}</Badge>
              </div>
            ))}
          </div>
        </Card>

        <Card title="Engine Loop">
          <div className="space-y-2 text-sm">
            <Row k="Status" v={eng.running ? <Badge tone="green">RUNNING</Badge> : <Badge tone="slate">paused</Badge>} />
            <Row k="Auto-improve" v={eng.auto_improve ? "on" : "off"} />
            <Row k="Iteration" v={fmt(eng.iteration, 0)} />
            <Row k="Interval" v={`${eng.interval_seconds ?? 60}s`} />
            <Row k="Last run" v={eng.last_run ? new Date(eng.last_run).toLocaleTimeString() : "—"} />
          </div>
          <div className="mt-3 rounded-lg bg-slate-950 p-2 text-[11px] leading-snug text-slate-400">{eng.last_note || "—"}</div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Recent Signals">
          <TableHead cols={["Symbol", "Type", "Dir", "Score"]} />
          {(data.recent_signals || []).map((s: any) => (
            <Row3 key={s.id} cols={[s.symbol, s.signal_type, <Badge tone={s.direction === "long" ? "green" : "red"}>{s.direction}</Badge>, fmt(s.confluence_score, 1)]} />
          ))}
          {(data.recent_signals || []).length === 0 && <div className="py-4 text-center text-xs text-slate-600">No signals yet</div>}
        </Card>
        <Card title="Recent Trades">
          <TableHead cols={["Symbol", "Dir", "Outcome", "R"]} />
          {(data.recent_trades || []).map((t: any) => (
            <Row3
              key={t.id}
              cols={[
                t.symbol,
                <Badge tone={t.direction === "long" ? "green" : "red"}>{t.direction}</Badge>,
                <Badge tone={t.outcome === "tp" ? "green" : t.outcome === "sl" ? "red" : "amber"}>{t.outcome || "open"}</Badge>,
                fmt(t.r_multiple, 2),
              ]}
            />
          ))}
          {(data.recent_trades || []).length === 0 && <div className="py-4 text-center text-xs text-slate-600">No trades yet</div>}
        </Card>
      </div>
    </div>
  );
}

function Center() {
  return (
    <div className="grid h-64 place-items-center">
      <Spinner className="h-8 w-8" />
    </div>
  );
}
function Row({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between border-b border-slate-800/60 py-1 last:border-0">
      <span className="text-slate-500">{k}</span>
      <span className="text-slate-200">{v}</span>
    </div>
  );
}
function TableHead({ cols }: { cols: string[] }) {
  return (
    <div className="mb-1 grid grid-cols-4 gap-2 border-b border-slate-800 pb-1 text-[11px] uppercase tracking-wide text-slate-500">
      {cols.map((c, i) => (
        <div key={i}>{c}</div>
      ))}
    </div>
  );
}
function Row3({ cols }: { cols: React.ReactNode[] }) {
  return (
    <div className="grid grid-cols-4 gap-2 border-b border-slate-800/60 py-1.5 text-sm text-slate-300 last:border-0">
      {cols.map((c, i) => (
        <div key={i} className="min-w-0 truncate">{c}</div>
      ))}
    </div>
  );
}
