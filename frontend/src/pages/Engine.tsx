import React, { useState } from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Button, Spinner, cx, fmt, scoreTone } from "../components/ui";

export function Engine() {
  const eng = useAsync<any>(() => api.get("/engine"), []);
  const scores = useAsync<any[]>(() => api.get("/scores"), []);
  const [busy, setBusy] = useState(false);
  const [tickMsg, setTickMsg] = useState("");

  const patch = async (body: any) => {
    setBusy(true);
    try { await api.post("/engine", body); eng.reload(); } finally { setBusy(false); }
  };
  const tick = async () => {
    setBusy(true);
    try {
      const r = await api.post("/engine/tick", {});
      setTickMsg(r?.note || JSON.stringify(r));
      eng.reload();
      scores.reload();
    } catch (e: any) { setTickMsg(e?.message || "tick failed"); } finally { setBusy(false); }
  };

  const e = eng.data || {};

  return (
    <div className="space-y-4">
      <Card title="Quality loop control">
        {eng.loading ? <div className="grid h-24 place-items-center"><Spinner /></div> : (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-4">
              <Toggle label="Running" on={!!e.running} disabled={busy} onChange={(v) => patch({ running: v })} />
              <Toggle label="Auto-improve" on={!!e.auto_improve} disabled={busy} onChange={(v) => patch({ auto_improve: v })} />
            </div>
            <div className="flex items-center gap-3">
              <span className="text-sm text-slate-400">Interval (s)</span>
              <input
                type="number" min={5} defaultValue={e.interval_seconds || 60}
                className="w-24 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm"
                onBlur={(ev) => patch({ interval_seconds: Math.max(5, +ev.target.value) })}
              />
              <Button onClick={tick} disabled={busy}>{busy ? "Running…" : "Run one tick"}</Button>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <Info k="Iteration" v={fmt(e.iteration, 0)} />
              <Info k="Last run" v={e.last_run ? new Date(e.last_run).toLocaleString() : "—"} />
              <Info k="Running" v={e.running ? "yes" : "no"} />
              <Info k="Auto-improve" v={e.auto_improve ? "yes" : "no"} />
            </div>
            {tickMsg && <div className="rounded-lg bg-slate-950 p-2 text-[11px] text-slate-400">{tickMsg}</div>}
            <div className="rounded-lg bg-slate-950 p-2 text-[11px] leading-snug text-slate-400">{e.last_note || "—"}</div>
          </div>
        )}
      </Card>

      <Card title="Module scores (this loop)">
        {scores.loading ? <div className="grid h-24 place-items-center"><Spinner /></div> : (
          <div className="space-y-2">
            {(scores.data || []).map((s: any) => (
              <div key={s.module_id} className="flex items-center gap-3">
                <div className="w-10 text-xs font-mono text-slate-400">{s.module_id}</div>
                <div className="flex-1 truncate text-sm text-slate-300">{s.module_name}</div>
                <div className="h-2 w-48 overflow-hidden rounded bg-slate-800">
                  <div className={cx("h-full", s.score >= 9 ? "bg-brand-500" : s.score >= 7 ? "bg-amber-500" : "bg-red-500")} style={{ width: `${s.score * 10}%` }} />
                </div>
                <Badge tone={scoreTone(s.score)}>{s.score.toFixed(1)}</Badge>
              </div>
            ))}
            {(scores.data || []).length === 0 && <div className="text-xs text-slate-600">No scores yet</div>}
          </div>
        )}
      </Card>
    </div>
  );
}

function Toggle({ label, on, onChange, disabled }: { label: string; on: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <button disabled={disabled} onClick={() => onChange(!on)} className="flex items-center gap-2 text-sm">
      <span className={cx("relative h-5 w-9 rounded-full transition", on ? "bg-brand-500" : "bg-slate-700")}>
        <span className={cx("absolute top-0.5 h-4 w-4 rounded-full bg-white transition", on ? "left-4" : "left-0.5")} />
      </span>
      {label}
    </button>
  );
}
function Info({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="rounded-lg bg-slate-950 p-2">
      <div className="text-[11px] uppercase tracking-wide text-slate-500">{k}</div>
      <div className="text-slate-200">{v}</div>
    </div>
  );
}
