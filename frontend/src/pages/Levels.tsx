import React, { useState } from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Button, Modal, Field, inputCls, Spinner, EmptyState, fmt } from "../components/ui";

const KIND_TONE: any = { support: "green", resistance: "red", order_block: "purple", inside_bar: "blue" };

export function Levels() {
  const { data, loading, reload } = useAsync<any[]>(() => api.get("/levels"), []);
  const [items, setItems] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const [creating, setCreating] = useState(false);

  React.useEffect(() => { if (data) setItems(data); }, [data]);

  const save = async (form: any, id?: number) => {
    const payload = {
      symbol: form.symbol, kind: form.kind,
      price_low: +form.price_low, price_high: +form.price_high,
      strength: +form.strength || 0, touches: +form.touches || 1, timeframe: form.timeframe, notes: form.notes,
    };
    if (id) { const l = await api.put(`/levels/${id}`, payload); setItems(items.map((x) => (x.id === id ? l : x))); }
    else { const l = await api.post("/levels", payload); setItems([l, ...items]); }
  };
  const del = async (id: number) => {
    if (!confirm("Delete level?")) return;
    const backup = items;
    setItems(items.filter((x) => x.id !== id));
    try { await api.del(`/levels/${id}`); } catch (e: any) { setItems(backup); alert(e?.message); }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-end"><Button onClick={() => { setEdit(null); setCreating(true); }}>New level</Button></div>
      {loading ? <div className="grid h-64 place-items-center"><Spinner /></div> :
        items.length === 0 ? <EmptyState title="No levels" hint="S/R and order-block zones appear here" action={<Button onClick={() => { setEdit(null); setCreating(true); }}>Add</Button>} /> :
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-[11px] uppercase tracking-wide text-slate-500">
                <tr><th className="py-2 pr-2">Symbol</th><th className="py-2 pr-2">Kind</th><th className="py-2 pr-2">Low</th><th className="py-2 pr-2">High</th><th className="py-2 pr-2">Strength</th><th className="py-2 pr-2">Touches</th><th className="py-2 pr-2">TF</th><th className="py-2 pr-2"></th></tr>
              </thead>
              <tbody>
                {items.map((l) => (
                  <tr key={l.id} className="border-t border-slate-800/60">
                    <td className="py-2 pr-2 font-medium text-slate-200">{l.symbol}</td>
                    <td className="py-2 pr-2"><Badge tone={KIND_TONE[l.kind] || "slate"}>{l.kind}</Badge></td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(l.price_low)}</td>
                    <td className="py-2 pr-2 text-slate-300">{fmt(l.price_high)}</td>
                    <td className="py-2 pr-2 text-slate-400">{fmt(l.strength, 2)}</td>
                    <td className="py-2 pr-2 text-slate-400">{l.touches}</td>
                    <td className="py-2 pr-2 text-slate-400">{l.timeframe}</td>
                    <td className="py-2 pr-2 text-right">
                      <button className="text-xs text-blue-300 hover:underline" onClick={() => { setEdit(l); setCreating(true); }}>edit</button>{" "}
                      <button className="text-xs text-red-300 hover:underline" onClick={() => del(l.id)}>del</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>}
      {creating && <LevelModal initial={edit} onClose={() => setCreating(false)} onSave={save} />}
    </div>
  );
}

function LevelModal({ initial, onClose, onSave }: any) {
  const [form, setForm] = useState({
    symbol: initial?.symbol || "BTCUSDT", kind: initial?.kind || "support",
    price_low: initial?.price_low || 0, price_high: initial?.price_high || 0,
    strength: initial?.strength || 0, touches: initial?.touches || 1, timeframe: initial?.timeframe || "1h", notes: initial?.notes || "",
  });
  const [busy, setBusy] = useState(false);
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const submit = async () => {
    setBusy(true);
    try { await onSave(form, initial?.id); onClose(); } catch (e: any) { alert(e?.message || "Save failed"); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={initial ? "Edit level" : "New level"}>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Symbol"><input className={inputCls} value={form.symbol} onChange={(e) => set("symbol", e.target.value)} /></Field>
        <Field label="Kind">
          <select className={inputCls} value={form.kind} onChange={(e) => set("kind", e.target.value)}>
            {["support", "resistance", "order_block", "inside_bar"].map((k) => <option key={k}>{k}</option>)}
          </select>
        </Field>
        <Field label="Price low"><input type="number" className={inputCls} value={form.price_low} onChange={(e) => set("price_low", +e.target.value)} /></Field>
        <Field label="Price high"><input type="number" className={inputCls} value={form.price_high} onChange={(e) => set("price_high", +e.target.value)} /></Field>
        <Field label="Strength"><input type="number" step="0.1" className={inputCls} value={form.strength} onChange={(e) => set("strength", +e.target.value)} /></Field>
        <Field label="Touches"><input type="number" className={inputCls} value={form.touches} onChange={(e) => set("touches", +e.target.value)} /></Field>
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
        <Button onClick={submit} disabled={busy}>{busy ? "Saving…" : "Save"}</Button>
      </div>
    </Modal>
  );
}
