import React, { useMemo, useState } from "react";
import { api, ApiError } from "../api";
import { useAsync, Card, Badge, Button, Modal, Field, inputCls, Spinner, EmptyState, fmt, cx } from "../components/ui";

const STATUS_TONES: any = { pending: "amber", fired: "blue", filled: "green", resolved: "green", rejected: "red", expired: "slate" };

export function Signals() {
  const { data, loading, reload } = useAsync<any[]>(() => api.get("/signals?limit=400"), []);
  const [items, setItems] = useState<any[]>([]);
  const [filter, setFilter] = useState("all");
  const [genOpen, setGenOpen] = useState(false);
  const [newOpen, setNewOpen] = useState(false);
  const [analyze, setAnalyze] = useState<any>(null);

  React.useEffect(() => {
    if (data) setItems(data);
  }, [data]);

  const filtered = useMemo(() => (filter === "all" ? items : items.filter((s) => s.status === filter)), [items, filter]);

  const del = async (id: number) => {
    if (!confirm("Delete this signal?")) return;
    const backup = items;
    setItems(items.filter((s) => s.id !== id));
    try {
      await api.del(`/signals/${id}`);
    } catch (e: any) {
      setItems(backup);
      alert(e?.message || "Delete failed");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        {["all", "pending", "resolved", "fired", "rejected"].map((f) => (
          <button key={f} onClick={() => setFilter(f)} className={cx("rounded-lg px-3 py-1.5 text-sm", f === filter ? "bg-brand-500 text-white" : "bg-slate-800 text-slate-300")}>
            {f}
          </button>
        ))}
        <div className="ml-auto flex gap-2">
          <Button variant="ghost" onClick={() => setGenOpen(true)}>Generate</Button>
          <Button variant="ghost" onClick={() => setNewOpen(true)}>New</Button>
          <Button onClick={reload}>Refresh</Button>
        </div>
      </div>

      {loading ? (
        <div className="grid h-64 place-items-center"><Spinner className="h-8 w-8" /></div>
      ) : filtered.length === 0 ? (
        <EmptyState title="No signals" hint="Generate one from the engine or create manually" action={<Button onClick={() => setGenOpen(true)}>Generate signal</Button>} />
      ) : (
        <Card title={`Signals (${filtered.length})`} className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-[11px] uppercase tracking-wide text-slate-500">
              <tr>
                <th className="py-2 pr-2">Symbol</th>
                <th className="py-2 pr-2">Type</th>
                <th className="py-2 pr-2">Dir</th>
                <th className="py-2 pr-2">Struct</th>
                <th className="py-2 pr-2">Entry</th>
                <th className="py-2 pr-2">Stop</th>
                <th className="py-2 pr-2">Target</th>
                <th className="py-2 pr-2">Conf</th>
                <th className="py-2 pr-2">Status</th>
                <th className="py-2 pr-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((s) => (
                <tr key={s.id} className="border-t border-slate-800/60">
                  <td className="py-2 pr-2 font-medium text-slate-200">{s.symbol}</td>
                  <td className="py-2 pr-2 text-slate-300">{s.signal_type}</td>
                  <td className="py-2 pr-2"><Badge tone={s.direction === "long" ? "green" : "red"}>{s.direction}</Badge></td>
                  <td className="py-2 pr-2 text-slate-400">{s.market_structure}</td>
                  <td className="py-2 pr-2 text-slate-300">{fmt(s.entry)}</td>
                  <td className="py-2 pr-2 text-slate-400">{fmt(s.stop)}</td>
                  <td className="py-2 pr-2 text-slate-400">{fmt(s.target)}</td>
                  <td className="py-2 pr-2 text-slate-300">{fmt(s.confluence_score, 1)}</td>
                  <td className="py-2 pr-2"><Badge tone={STATUS_TONES[s.status] || "slate"}>{s.status}</Badge></td>
                  <td className="py-2 pr-2 text-right">
                    <button className="text-xs text-blue-300 hover:underline" onClick={() => loadAnalyze(s.symbol)}>analyze</button>{" "}
                    <button className="text-xs text-red-300 hover:underline" onClick={() => del(s.id)}>del</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {genOpen && <GenerateModal onClose={() => setGenOpen(false)} onCreated={(s) => { setItems([s, ...items]); setGenOpen(false); }} />}
      {newOpen && <CreateModal onClose={() => setNewOpen(false)} onCreated={(s) => { setItems([s, ...items]); setNewOpen(false); }} />}
      {analyze && (
        <Modal open onClose={() => setAnalyze(null)} title={`MTF Analysis — ${analyze.symbol}`}>
          <AnalyzeView data={analyze} />
        </Modal>
      )}
    </div>
  );

  async function loadAnalyze(symbol: string) {
    const d = await api.post("/signals/analyze", { symbol });
    setAnalyze(d);
  }
}

function GenerateModal({ onClose, onCreated }: { onClose: () => void; onCreated: (s: any) => void }) {
  const [symbol, setSymbol] = useState("BTCUSDT");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const submit = async () => {
    setBusy(true);
    setErr("");
    try {
      const s = await api.post("/signals/generate", { symbol });
      onCreated(s);
    } catch (e: any) {
      setErr(e?.message || "Generate failed");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal open onClose={onClose} title="Generate signal (engine)">
      <Field label="Symbol"><input className={inputCls} value={symbol} onChange={(e) => setSymbol(e.target.value)} /></Field>
      {err && <div className="mt-2 rounded bg-red-500/10 px-3 py-2 text-xs text-red-300">{err}</div>}
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
        <Button onClick={submit} disabled={busy}>{busy ? "Running…" : "Generate"}</Button>
      </div>
    </Modal>
  );
}

function CreateModal({ onClose, onCreated }: { onClose: () => void; onCreated: (s: any) => void }) {
  const [form, setForm] = useState({ symbol: "BTCUSDT", direction: "long", signal_type: "ORB_long", market_structure: "RANGE", timeframe: "15m", price: 0, entry: 0, stop: 0, target: 0, confluence_score: 7, rrr: 2, status: "pending", notes: "" });
  const [busy, setBusy] = useState(false);
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const submit = async () => {
    setBusy(true);
    try {
      const s = await api.post("/signals", form);
      onCreated(s);
    } catch (e: any) {
      alert(e?.message || "Create failed");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal open onClose={onClose} title="New signal">
      <div className="grid grid-cols-2 gap-3">
        <Field label="Symbol"><input className={inputCls} value={form.symbol} onChange={(e) => set("symbol", e.target.value)} /></Field>
        <Field label="Type"><input className={inputCls} value={form.signal_type} onChange={(e) => set("signal_type", e.target.value)} /></Field>
        <Field label="Direction"><select className={inputCls} value={form.direction} onChange={(e) => set("direction", e.target.value)}><option>long</option><option>short</option></select></Field>
        <Field label="Structure"><select className={inputCls} value={form.market_structure} onChange={(e) => set("market_structure", e.target.value)}><option>RANGE</option><option>UPTREND</option><option>DOWNTREND</option></select></Field>
        <Field label="Entry"><input type="number" className={inputCls} value={form.entry} onChange={(e) => set("entry", +e.target.value)} /></Field>
        <Field label="Stop"><input type="number" className={inputCls} value={form.stop} onChange={(e) => set("stop", +e.target.value)} /></Field>
        <Field label="Target"><input type="number" className={inputCls} value={form.target} onChange={(e) => set("target", +e.target.value)} /></Field>
        <Field label="Confluence"><input type="number" className={inputCls} value={form.confluence_score} onChange={(e) => set("confluence_score", +e.target.value)} /></Field>
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
        <Button onClick={submit} disabled={busy}>{busy ? "Saving…" : "Create"}</Button>
      </div>
    </Modal>
  );
}

function AnalyzeView({ data }: { data: any }) {
  if (!data) return null;
  return (
    <div className="max-h-[70vh] space-y-4 overflow-y-auto">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {data.analyses?.map((a: any) => (
          <div key={a.tf} className="rounded-lg border border-slate-800 bg-slate-950 p-2 text-xs">
            <div className="font-mono text-slate-400">{a.tf}</div>
            <div className="text-slate-200">state: {a.structure?.state}</div>
            <div className="text-slate-200">bias: {a.structure?.bias}</div>
            <div className="text-slate-200">vwap: {a.vwap?.bias}</div>
            <div className="text-slate-200">orb: {a.orb?.breakout || "—"}</div>
            <div className="text-slate-200">vol: {a.volume?.confirmed ? "✓" : "✗"}</div>
          </div>
        ))}
      </div>
      <div>
        <div className="mb-1 text-xs uppercase tracking-wide text-slate-500">Candidates ({data.candidates?.length || 0})</div>
        <div className="space-y-1">
          {(data.candidates || []).map((c: any, i: number) => (
            <div key={i} className="flex items-center gap-2 rounded-lg bg-slate-950 px-2 py-1.5 text-xs">
              <Badge tone={c.direction === "long" ? "green" : "red"}>{c.direction}</Badge>
              <span className="font-medium text-slate-200">{c.type}</span>
              {c.watch && <Badge tone="purple">watch</Badge>}
              <span className="ml-auto text-slate-400">conf {fmt(c.confluence_score, 1)}</span>
              <span className="text-slate-500">R:R {fmt(c.risk?.rrr, 2)}</span>
              <span className={c.risk?.allowed ? "text-brand-300" : "text-slate-600"}>{c.risk?.allowed ? "PASS" : "gate"}</span>
            </div>
          ))}
          {(data.candidates || []).length === 0 && <div className="text-xs text-slate-600">No candidates from current structure</div>}
        </div>
      </div>
      {data.signal && (
        <div className="rounded-lg border border-brand-500/30 bg-brand-500/5 p-2 text-xs text-brand-200">
          Primary actionable: {data.signal.type} {data.signal.direction} @ {fmt(data.signal.entry)}
        </div>
      )}
    </div>
  );
}
