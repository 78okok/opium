import React, { useState } from "react";
import { api } from "../api";
import { useAsync, Card, Badge, Button, Modal, Field, inputCls, Spinner, EmptyState } from "../components/ui";

const MODULES = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"];

export function Strategies() {
  const { data, loading, reload } = useAsync<any[]>(() => api.get("/strategies"), []);
  const [items, setItems] = useState<any[]>([]);
  const [edit, setEdit] = useState<any>(null);
  const [creating, setCreating] = useState(false);

  React.useEffect(() => { if (data) setItems(data); }, [data]);

  const save = async (form: any, id?: number) => {
    const payload = {
      name: form.name, description: form.description, is_active: form.is_active,
      enabled_modules: MODULES.filter((m) => form.modules[m]),
      params: form.params ? JSON.parse(form.params) : {},
    };
    if (id) {
      const s = await api.put(`/strategies/${id}`, payload);
      setItems(items.map((x) => (x.id === id ? s : x)));
    } else {
      const s = await api.post("/strategies", payload);
      setItems([s, ...items]);
    }
  };

  const del = async (id: number) => {
    if (!confirm("Delete strategy?")) return;
    const backup = items;
    setItems(items.filter((x) => x.id !== id));
    try { await api.del(`/strategies/${id}`); } catch (e: any) { setItems(backup); alert(e?.message); }
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-end"><Button onClick={() => { setEdit(null); setCreating(true); }}>New strategy</Button></div>
      {loading ? <div className="grid h-64 place-items-center"><Spinner /></div> :
        items.length === 0 ? <EmptyState title="No strategies" action={<Button onClick={() => { setEdit(null); setCreating(true); }}>Create</Button>} /> :
          <div className="grid gap-4 md:grid-cols-2">
            {items.map((s) => (
              <Card key={s.id} title={s.name} action={<div className="flex gap-2"><button className="text-xs text-blue-300 hover:underline" onClick={() => { setEdit(s); setCreating(true); }}>edit</button><button className="text-xs text-red-300 hover:underline" onClick={() => del(s.id)}>del</button></div>}>
                <p className="text-xs text-slate-400">{s.description}</p>
                <div className="mt-2 flex flex-wrap gap-1">
                  {String(s.enabled_modules).split(",").map((m) => <Badge key={m} tone="slate">{m}</Badge>)}
                  {s.is_active ? <Badge tone="green">active</Badge> : <Badge tone="slate">paused</Badge>}
                </div>
              </Card>
            ))}
          </div>}
      {creating && <StrategyModal initial={edit} onClose={() => setCreating(false)} onSave={save} />}
    </div>
  );
}

function StrategyModal({ initial, onClose, onSave }: { initial: any; onClose: () => void; onSave: (f: any, id?: number) => Promise<void> }) {
  const [form, setForm] = useState({
    name: initial?.name || "",
    description: initial?.description || "",
    is_active: initial?.is_active ?? true,
    modules: Object.fromEntries(MODULES.map((m) => [m, initial ? String(initial.enabled_modules).split(",").includes(m) : true])),
    params: initial?.params && initial.params !== "{}" ? initial.params : "{}",
  });
  const [busy, setBusy] = useState(false);
  const set = (k: string, v: any) => setForm((f) => ({ ...f, [k]: v }));
  const submit = async () => {
    setBusy(true);
    try {
      await onSave(form, initial?.id);
      onClose();
    } catch (e: any) { alert(e?.message || "Save failed"); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} title={initial ? "Edit strategy" : "New strategy"}>
      <div className="space-y-3">
        <Field label="Name"><input className={inputCls} value={form.name} onChange={(e) => set("name", e.target.value)} /></Field>
        <Field label="Description"><textarea className={inputCls} rows={2} value={form.description} onChange={(e) => set("description", e.target.value)} /></Field>
        <Field label="Enabled modules">
          <div className="flex flex-wrap gap-2">
            {MODULES.map((m) => (
              <label key={m} className="flex items-center gap-1 text-sm text-slate-300">
                <input type="checkbox" checked={!!form.modules[m]} onChange={(e) => set("modules", { ...form.modules, [m]: e.target.checked })} /> {m}
              </label>
            ))}
          </div>
        </Field>
        <Field label="Params (JSON)"><textarea className={inputCls} rows={2} value={form.params} onChange={(e) => set("params", e.target.value)} /></Field>
        <label className="flex items-center gap-2 text-sm text-slate-300"><input type="checkbox" checked={form.is_active} onChange={(e) => set("is_active", e.target.checked)} /> Active</label>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={busy}>{busy ? "Saving…" : "Save"}</Button>
        </div>
      </div>
    </Modal>
  );
}
