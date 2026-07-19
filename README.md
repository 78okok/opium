# Opium — Crypto Trading Agent (Price-Action, Multi-Timeframe)

A full-stack **crypto trading agent** that turns a set of modular, codeable
price-action rules into a runnable bot. It gathers analysis from **1h / 4h /
15m / 5m**, fuses the seven documented modules into a confluence-scored signal,
remembers the outcome of every signal in a **memory** store, and runs an
**auto-improvement + scoring loop** that grades each module 0–10 and tunes
parameters until everything is ≥ 9/10.

## The 7 modules (all implemented in `backend/app/engine/`)

| # | Module | File | Role |
|---|--------|------|------|
| M1 | Market Structure Detection | `structure.py` | Fractal swing highs/lows → UPTREND / DOWNTREND / RANGE + real-time structural-break alert |
| M2 | Opening Range Breakout (ORB) | `orb.py` | 15m (configurable 30m) range breakout, volume/RSI/VWAP/EMA confirmations, narrow-range flag, measured-move target & ATR stop |
| M3 | VWAP Bias & Bands | `vwap.py` | Session VWAP ±1σ/±2σ, bias gate, pullback-to-VWAP & VWAP-reclaim setups (no blind fades) |
| M4 | S/R + Inside Bar | `sr_insidebar.py` | Clustered S/R zones, inside-bar detection, retest confirmation, session confidence multiplier |
| M5 | Order Blocks | `orderblocks.py` | Last opposing candle before a BOS impulse → re-entry *watch* zone |
| M6 | Universal Volume / RVOL | `volume.py` | Non-negotiable RVOL gate used by every other module |
| M7 | Risk & Selectivity | `risk.py` | Max daily trades, min confluence, 1–2% sizing, ≥2:1 R:R floor, ATR volatility gate |

## Signal engine (`signal.py`)

`generate_signals()` analyses each timeframe, runs every enabled module, then
**combines** them: higher TFs set the directional *gate*, lower TFs produce the
*triggers*, and the confluence score is adjusted by (1) volume confirmation,
(2) multi-timeframe alignment, (3) the structure gate, and (4) the agent's
**memory** of how this exact signal type has performed historically.

## Memory (`memory.py`)

Every resolved signal — from backtests *and* live/forward testing — is recorded
keyed by `(signal_type, market_structure, direction)`. Before firing, the engine
looks this up; failing patterns are suppressed and the improvement loop tightens
their gate.

## Quality loop (`loop.py`, `scorer.py`, `improvement.py`)

A daemon thread runs every `interval_seconds` (default 60s) while the engine is
on:

1. **Score** — `scorer.py` grades each module 0–10 via deterministic self-tests.
2. **Improve** — `improvement.py` tunes parameters with a small grid search for
   any module < 9/10 and applies memory-driven tweaks (e.g. raise the volume
   gate when `ORB_long` keeps failing), logging the *why*.
3. **Forward-test** — runs the engine on the latest window and writes the real
   TP/SL outcome into memory.

## API

Auth: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`.
All other routes require a Bearer token.

Resources (full CRUD): `symbols`, `strategies`, `signals`, `trades`, `levels`,
`backtests`. Research/loop: `memory`, `memory/logs`, `scores`, `scores/run`,
`improvement/logs`, `improvement/run`, `engine`, `engine/tick`, `dashboard`.
Market (simulated feed): `market/candles`, `market/symbols`.
Engine: `signals/analyze` (MTF view, no persistence), `signals/generate`
(persists a signal), `backtests` (runs a walk-forward backtest).

Default login after seeding: **admin@opium.ai / admin1234**.

## Frontend (React + Vite + Tailwind)

A polished SPA in `frontend/` is served by FastAPI (it mounts `frontend/dist`
automatically when present):

- **Sidebar navigation** — Dashboard, Signals, Strategies, Backtests, Trades,
  Memory, Improvement, Levels/S&R, Market, Engine Loop.
- **Auth** — JWT login (PBKDF2), persisted in `localStorage`.
- **Dashboard** — KPI stats, live module score bars (0–10), engine-loop status,
  recent signals/trades, memory win-rate.
- **CRUD flows** — Signals (generate from engine, MTF analyze modal, manual
  create, optimistic delete), Strategies, Trades, Levels, Backtests (run
  walk-forward) — all with **empty states**, **loading spinners** and
  **optimistic updates**.
- **Memory** — outcomes by signal type + rolling outcome log.
- **Improvement / Engine** — live scores, improvement log (the *why*), and loop
  controls (start/stop, auto-improve, interval, run-one-tick).
- **Market** — candlestick + session-VWAP chart per symbol/timeframe.
- Responsive (collapsible sidebar on mobile), dark theme.

## Run

```bash
# Backend
pip install --break-system-packages -r requirements.txt
python3 -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000

# Frontend (dev)
cd frontend && npm install && npm run dev        # http://localhost:5173 (proxies /api -> :8000)
# or build and let FastAPI serve it
cd frontend && npm install && npm run build      # writes frontend/dist; restart uvicorn to mount it
```

The DB is created and seeded automatically on first start (admin, symbols,
default strategy, score-cards, demo signals/trades/memory, backtests, levels,
and the engine loop turned on).

## Architecture

```
backend/app/
  config.py          constants, DEFAULT_PARAMS, MODULES
  db.py / models.py  SQLAlchemy models + session
  security.py        PBKDF2 password hashing + JWT
  engine/
    indicators.py    pure-Python EMA/ATR/RSI/VWAP/RVOL/pivots
    structure.py orb.py vwap.py sr_insidebar.py orderblocks.py volume.py risk.py
    signal.py        multi-timeframe combine + memory lookup
    market_data.py   deterministic synthetic OHLCV (swap for a real feed)
    memory.py backtest.py scorer.py improvement.py loop.py
  routers/           auth, market, api (resources + research + dashboard)
  seed.py main.py
frontend/
  src/
    api.ts auth.tsx App.tsx components/ pages/
```
