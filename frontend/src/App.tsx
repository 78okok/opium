import React, { useState } from "react";
import { useAuth } from "./auth";
import { Login } from "./pages/Login";
import { Dashboard } from "./pages/Dashboard";
import { Signals } from "./pages/Signals";
import { Strategies } from "./pages/Strategies";
import { Backtests } from "./pages/Backtests";
import { Trades } from "./pages/Trades";
import { Memory } from "./pages/Memory";
import { Improvement } from "./pages/Improvement";
import { Levels } from "./pages/Levels";
import { Engine } from "./pages/Engine";
import { Market } from "./pages/Market";
import { Spinner, cx } from "./components/ui";

type View =
  | "dashboard"
  | "signals"
  | "strategies"
  | "backtests"
  | "trades"
  | "memory"
  | "improvement"
  | "levels"
  | "engine"
  | "market";

const NAV: { id: View; label: string; icon: string }[] = [
  { id: "dashboard", label: "Dashboard", icon: "▦" },
  { id: "signals", label: "Signals", icon: "⚡" },
  { id: "strategies", label: "Strategies", icon: "❖" },
  { id: "backtests", label: "Backtests", icon: "📈" },
  { id: "trades", label: "Trades", icon: "⇄" },
  { id: "memory", label: "Memory", icon: "🧠" },
  { id: "improvement", label: "Improvement", icon: "↻" },
  { id: "levels", label: "Levels / S&R", icon: "⚏" },
  { id: "market", label: "Market", icon: "💹" },
  { id: "engine", label: "Engine Loop", icon: "⚙" },
];

const TITLES: Record<View, string> = {
  dashboard: "Dashboard",
  signals: "Signals",
  strategies: "Strategies",
  backtests: "Backtests",
  trades: "Trades",
  memory: "Agent Memory",
  improvement: "Auto-Improvement Log",
  levels: "Levels & Order Blocks",
  market: "Market Feed",
  engine: "Engine / Quality Loop",
};

function Sidebar({ view, setView, open }: { view: View; setView: (v: View) => void; open: boolean }) {
  return (
    <aside
      className={cx(
        "fixed inset-y-0 left-0 z-40 w-60 transform border-r border-slate-800 bg-slate-950 p-4 transition-transform md:static md:translate-x-0",
        open ? "translate-x-0" : "-translate-x-full"
      )}
    >
      <div className="mb-6 flex items-center gap-2 px-1">
        <div className="grid h-8 w-8 place-items-center rounded-lg bg-brand-500 font-bold text-white">O</div>
        <div className="text-sm font-semibold text-slate-100">Opium Agent</div>
      </div>
      <nav className="space-y-1">
        {NAV.map((n) => (
          <button
            key={n.id}
            onClick={() => setView(n.id)}
            className={cx(
              "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition",
              view === n.id ? "bg-brand-500/15 text-brand-300" : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
            )}
          >
            <span className="w-4 text-center">{n.icon}</span>
            {n.label}
          </button>
        ))}
      </nav>
      <div className="absolute bottom-4 left-4 right-4 text-[10px] leading-tight text-slate-600">
        Price-action MTF agent · v1.0
      </div>
    </aside>
  );
}

export default function App() {
  const { user, loading, logout } = useAuth();
  const [view, setView] = useState<View>("dashboard");
  const [navOpen, setNavOpen] = useState(false);

  if (loading)
    return (
      <div className="grid h-full place-items-center bg-[#0b0f17]">
        <Spinner className="h-8 w-8" />
      </div>
    );
  if (!user) return <Login />;

  return (
    <div className="flex h-full bg-[#0b0f17]">
      <Sidebar view={view} setView={(v) => { setView(v); setNavOpen(false); }} open={navOpen} />
      {navOpen && <div className="fixed inset-0 z-30 bg-black/50 md:hidden" onClick={() => setNavOpen(false)} />}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-800 bg-slate-950/80 px-4 py-3">
          <button className="text-slate-300 md:hidden" onClick={() => setNavOpen((o) => !o)}>☰</button>
          <h1 className="text-base font-semibold text-slate-100">{TITLES[view]}</h1>
          <div className="ml-auto flex items-center gap-3 text-sm text-slate-400">
            <span className="hidden sm:inline">{user.name}</span>
            <button onClick={logout} className="rounded-lg border border-slate-700 px-2 py-1 text-xs hover:bg-slate-800">
              Logout
            </button>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          {view === "dashboard" && <Dashboard />}
          {view === "signals" && <Signals />}
          {view === "strategies" && <Strategies />}
          {view === "backtests" && <Backtests />}
          {view === "trades" && <Trades />}
          {view === "memory" && <Memory />}
          {view === "improvement" && <Improvement />}
          {view === "levels" && <Levels />}
          {view === "market" && <Market />}
          {view === "engine" && <Engine />}
        </main>
      </div>
    </div>
  );
}
