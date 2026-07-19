import React, { useState } from "react";
import { useAuth } from "../auth";
import { Button, Field, inputCls } from "../components/ui";

export function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState("admin@opium.ai");
  const [password, setPassword] = useState("admin1234");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      await login(email, password);
    } catch (e: any) {
      setErr(e?.message || "Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid h-full place-items-center bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 p-4">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
        <div className="mb-1 flex items-center gap-2">
          <div className="grid h-9 w-9 place-items-center rounded-lg bg-brand-500 font-bold text-white">O</div>
          <div className="text-lg font-semibold text-slate-100">Opium Trading Agent</div>
        </div>
        <p className="mb-5 text-xs text-slate-500">Multi-timeframe price-action bot · sign in to continue</p>
        <div className="space-y-3">
          <Field label="Email">
            <input className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Field label="Password">
            <input type="password" className={inputCls} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          {err && <div className="rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-300">{err}</div>}
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? "Signing in…" : "Sign in"}
          </Button>
          <div className="text-center text-[11px] text-slate-600">Demo: admin@opium.ai / admin1234</div>
        </div>
      </form>
    </div>
  );
}
