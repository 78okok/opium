import React, { useState } from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Button, Spinner, EmptyState, fmt, cx } from "../components/ui";

export function Improvement() {
  const scores = useAsync<any[]>(() => api.get("/scores"), []);
  const logs = useAsync<any[]>(() => api.get("/improvement/logs?limit=200"), []);
  const [busyR, setBusyR] = useState(false);
  const [busyI, setBusyI] = useState(false);

  const runScores = async () => {
    setBusyR(true);
    try { await api.post("/scores/run"); scores.reload(); } finally { setBusyR(false); }
  };
  const runImprove = async () => {
    setBusyI(true);
    try { await api.post("/improvement/run"); logs.reload(); scores.reload(); } finally { setBusyI(false); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button onClick={runScores} disabled={busyR}>{busyR ? "Scoring…" : "Re-score modules"}</Button>
        <Button variant="ghost" onClick={runImprove} disabled={busyI}>{busyI ? "Improving…" : "Run improvement step"}</Button>
        <span className="text-xs text-slate-500">The loop also runs automatically every tick while the engine is on.</span>
      </div>

      <Card title="Live module scores (0–10)">
        {scores.loading ? <div className="grid h-32 place-items-center"><Spinner /></div> :
          <div className="space-y-2">
            {(scores.data || []).map((s: any) => (
              <div key={s.module_id} className="flex items-center gap-3">
                <div className="w-10 text-xs font-mono text-slate-400">{s.module_id}</div>
                <div className="flex-1 truncate text-sm text-slate-300">{s.module_name}</div>
                <div className="h-2 w-48 overflow-hidden rounded bg-slate-800">
                  <div className={cx("h-full", s.score >= 9 ? "bg-brand-500" : s.score >= 7 ? "bg-amber-500" : "bg-red-500")} style={{ width: `${s.score * 10}%` }} />
                </div>
                <Badge tone={s.score >= 9 ? "green" : s.score >= 7 ? "amber" : "red"}>{s.score.toFixed(1)}</Badge>
              </div>
            ))}
            {(scores.data || []).length === 0 && <EmptyState title="No scores yet" />}
          </div>}
      </Card>

      <Card title="Improvement log (why & what changed)" className="overflow-x-auto">
        {logs.loading ? <div className="grid h-32 place-items-center"><Spinner /></div> :
          <div className="max-h-[60vh] space-y-1 overflow-y-auto">
            {(logs.data || []).map((l: any) => {
              const cs = JSON.parse(l.change_summary || "{}");
              return (
                <div key={l.id} className="rounded-lg bg-slate-950 px-3 py-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={l.action === "memory-tune" ? "purple" : l.action === "tune" ? "blue" : "slate"}>{l.action}</Badge>
                    <span className="font-medium text-slate-200">{l.module_name}</span>
                    <span className="text-slate-500">{fmt(l.before_score, 1)} → {fmt(l.after_score, 1)}</span>
                    <span className="ml-auto text-slate-600">{new Date(l.created_at).toLocaleTimeString()}</span>
                  </div>
                  {Object.keys(cs).length > 0 && (
                    <div className="mt-1 font-mono text-[11px] text-brand-300">
                      {Object.entries(cs).map(([k, v]) => `${k}=${v}`).join("  ")}
                    </div>
                  )}
                  <div className="mt-1 text-slate-400">{l.reason}</div>
                </div>
              );
            })}
            {(logs.data || []).length === 0 && <EmptyState title="No improvement actions yet" hint="Start the engine loop or click 'Run improvement step'" />}
          </div>}
      </Card>
    </div>
  );
}
