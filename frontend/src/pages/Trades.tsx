import React, { useState } from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Button, Modal, Field, inputCls, Spinner, EmptyState, fmt } from "../components/ui";

const OUT_TONE: any = { tp: "green", sl: "red", be: "amber", manual: "slate" };

export function Trades() {
  const { data, loading, reload } = useAsync<any[]>(() => api.get("/trades?limit=400"), []);
  const [items, setItems] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const [creating, setCreating] = useState(false);

  React.useEffect(() => { if (data) setItems(data); }, [data]);

  const save = async (form: any, id?: number) => {
    const payload = {
      symbol: form.symbol, direction: form.direction, entry: +form.entry, stop: +form.stop, target: +form.target,
      size: +form.size || 0, risk_pct: +form.risk_pct || 0, status: form.status, outcome: form.outcome || null,
      exit_price: form.exit_price ? +form.exit_price : null, r_multiple: +form.r_multiple || 0, notes: form.notes,
    };
    if (id) { const t = await api.put(`/trades/${id}`, payload); setItems(items.map((x) => (x.id === id ? t : x))); }
    else { const t = await api.post("/trades", payload); setItems([t, ...items]); }
  };

  const del = async (id: number) => {
    if (!confirm("Delete trade?")) return;
    const backup = items;
    setItems(items.filter((x) => x.id !== id));
    try { await api.del(`/trades/${id}`); } catch (e: any) { setItems(backup); alert(e?.message); }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={reload}>Refresh</Button>
        <Button onClick={() => { setEdit(null); setCreating(true); }}>New trade</Button>
      </div>
      {loading ? <div className="grid h-64 place-items-center"><Spinner /></div> :
        items.length === 0 ? <EmptyState title="No trades" action={<Button onClick={() => { setEdit(null); setCreating(true); }}>Create</Button>} /> :
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-[11px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="py-2 pr-2">Symbol</th><th className="py-2 pr-2">Dir</th><th className="py-2 pr-2">Entry</th>
                  <th className="py-2 pr-2">Stop</th><th className="py-2 pr-2">Target</th><th className="py-2 pr-2">Status</th>
                  <th className="py-2 pr-2">Outcome</th><th className="py-2 pr-2">R</th><th className="py-2 pr-2"></th>
                </tr>
              </thead>
              <tbody>
                {items.map((t) => (
                  <tr key={t.id} className="border-t border-slate-800/60">
                    <td className="py-2 pr-2 font-medium text-slate-200">{t.symbol}</td>
                    <td className="py-2 pr-2"><Badge tone={t.direction === "long" ? "green" : "red"}>{t.direction}</Badge></td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(t.entry)}</td>
                    <td className="py-2 pr-2 text-slate-400">{fmt(t.stop)}</td>
                    <td className="py-2 pr-2 text-slate-400">{fmt(t.target)}</td>
                    <td className="py-2 pr-2 text-slate-300">{t.status}</td>
                    <td className="py-2 pr-2">{t.outcome ? <Badge tone={OUT_TONE[t.outcome] || "slate"}>{t.outcome}</Badge> : <span className="text-slate-600">—</span>}</td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(t.r_multiple, 2)}</td>
                    <td className="py-2 pr-2 text-right">
                      <button className="text-xs text-blue-300 hover:underline" onClick={() => { setEdit(t); setCreating(true); }}>edit</button>{" "}
                      <button className="text-xs text-red-300 hover:underline" onClick={() => del(t.id)}>del</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>}
      {creating && <TradeModal initial={edit} onClose={() => setCreating(false)} onSave={save} />}
    </div>
  );
}

function TradeModal({ initial, onClose, onSave }: any) {
  const [form, setForm] = useState({
    symbol: initial?.symbol || "BTCUSDT", direction: initial?.direction || "long", entry: initial?.entry || 0,
    stop: initial?.stop || 0, target: initial?.target || 0, size: initial?.size || 0, risk_pct: initial?.risk_pct || 0,
    status: initial?.status || "open", outcome: initial?.outcome || "", exit_price: initial?.exit_price || 0, r_multiple: initial?.r_multiple || 0, notes: initial?.notes || "",
  });
  const [busy, setBusy] = useState(false);
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const submit = async () => {
    setBusy(true);
    try { await onSave(form, initial?.id); onClose(); } catch (e: any) { alert(e?.message || "Save failed"); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={initial ? "Edit trade" : "New trade"}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Symbol"><input className={inputCls} value={form.symbol} onChange={(e) => set("symbol", e.target.value)} /></Field>
        <Field label="Direction"><select className={inputCls} value={form.direction} onChange={(e) => set("direction", e.target.value)}><option>long</option><option>short</option></select></Field>
        <Field label="Entry"><input type="number" className={inputCls} value={form.entry} onChange={(e) => set("entry", +e.target.value)} /></Field>
        <Field label="Stop"><input type="number" className={inputCls} value={form.stop} onChange={(e) => set("stop", +e.target.value)} /></Field>
        <Field label="Target"><input type="number" className={inputCls} value={form.target} onChange={(e) => set("target", +e.target.value)} /></Field>
        <Field label="Status"><input className={inputCls} value={form.status} onChange={(e) => set("status", e.target.value)} /></Field>
        <Field label="Outcome"><input className={inputCls} value={form.outcome} onChange={(e) => set("outcome", e.target.value)} placeholder="tp/sl/be" /></Field>
        <Field label="R multiple"><input type="number" className={inputCls} value={form.r_multiple} onChange={(e) => set("r_multiple", +e.target.value)} /></Field>
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
        <Button onClick={submit} disabled={busy}>{busy ? "Saving…" : "Save"}</Button>
      </div>
    </Modal>
  );
}
