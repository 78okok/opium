import React, { useState } from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Button, Modal, Field, inputCls, Spinner, EmptyState, fmt, pct } from "../components/ui";

export function Backtests() {
  const { data, loading, reload } = useAsync<any[]>(() => api.get("/backtests"), []);
  const [items, setItems] = useState<any[]>([]);
  const [runOpen, setRunOpen] = useState(false);
  const [running, setRunning] = useState(false);

  React.useEffect(() => { if (data) setItems(data); }, [data]);

  const del = async (id: number) => {
    if (!confirm("Delete backtest?")) return;
    const backup = items;
    setItems(items.filter((x) => x.id !== id));
    try { await api.del(`/backtests/${id}`); } catch (e: any) { setItems(backup); alert(e?.message); }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={reload}>Refresh</Button>
        <Button onClick={() => setRunOpen(true)}>Run backtest</Button>
      </div>
      {loading ? <div className="grid h-64 place-items-center"><Spinner /></div> :
        items.length === 0 ? <EmptyState title="No backtests" hint="Run a walk-forward backtest over the simulated feed" action={<Button onClick={() => setRunOpen(true)}>Run</Button>} /> :
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-[11px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="py-2 pr-2">Name</th><th className="py-2 pr-2">Symbol</th><th className="py-2 pr-2">TF</th>
                  <th className="py-2 pr-2">Trades</th><th className="py-2 pr-2">Win%</th><th className="py-2 pr-2">Avg R</th>
                  <th className="py-2 pr-2">PF</th><th className="py-2 pr-2">Max DD</th><th className="py-2 pr-2"></th>
                </tr>
              </thead>
              <tbody>
                {items.map((b: any) => (
                  <tr key={b.id} className="border-t border-slate-800/60">
                    <td className="py-2 pr-2 font-medium text-slate-200">{b.name}</td>
                    <td className="py-2 pr-2 text-slate-300">{b.symbol}</td>
                    <td className="py-2 pr-2 text-slate-400">{b.timeframe}</td>
                    <td className="py-2 pr-2 text-slate-300">{b.trades}</td>
                    <td className="py-2 pr-2 text-slate-300">{pct(b.win_rate)}</td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(b.avg_r)}</td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(b.profit_factor)}</td>
                    <td className="py-2 pr-2 text-slate-400">{fmt(b.max_drawdown)}</td>
                    <td className="py-2 pr-2 text-right"><button className="text-xs text-red-300 hover:underline" onClick={() => del(b.id)}>del</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>}
      {runOpen && (
        <RunModal
          onClose={() => setRunOpen(false)}
          onDone={(b: any) => { setItems([b, ...items]); setRunOpen(false); }}
          running={running}
          setRunning={setRunning}
        />
      )}
    </div>
  );
}

function RunModal({ onClose, onDone, running, setRunning }: any) {
  const [form, setForm] = useState({ name: "", symbol: "BTCUSDT", timeframe: "5m", note: "" });
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const submit = async () => {
    setRunning(true);
    try {
      const b = await api.post("/backtests", form);
      onDone(b);
    } catch (e: any) { alert(e?.message || "Backtest failed"); } finally { setRunning(false); }
  };
  return (
    <Modal open onClose={onClose} title="Run backtest">
      <div className="space-y-3">
        <Field label="Symbol"><input className={inputCls} value={form.symbol} onChange={(e) => set("symbol", e.target.value)} /></Field>
        <Field label="Timeframe">
          <select className={inputCls} value={form.timeframe} onChange={(e) => set("timeframe", e.target.value)}>
            {["5m", "15m", "1h", "4h"].map((t) => <option key={t}>{t}</option>)}
          </select>
        </Field>
        <Field label="Name (optional)"><input className={inputCls} value={form.name} onChange={(e) => set("name", e.target.value)} /></Field>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={running}>{running ? "Running walk-forward…" : "Run"}</Button>
        </div>
      </div>
    </Modal>
  );
}
