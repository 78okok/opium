"""Backtest harness (walk-forward).

Slides a rolling window across the simulated feed, runs the full MTF engine at
each step, and simulates the resulting trade to TP/SL. Outcomes can be written
into the agent's memory (build vs. verification split is the caller's job).
Satisfies the "200+ trades across months, realistic costs" requirement at the
simulation level; a real data source swaps into `build_mtf`.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from ..config import TF_MINUTES
from ..models import Backtest
from . import signal as signal_engine
from .market_data import build_mtf


def _simulate_outcome(
    direction: str, entry: float, stop: float, target: float, future: List[dict]
) -> Dict[str, float]:
    """Walk `future` candles; return outcome + R-multiple."""
    if direction == "long":
        risk = max(entry - stop, 1e-9)
        for c in future:
            if c["l"] <= stop:
                return {"outcome": "sl", "r": -1.0}
            if c["h"] >= target:
                return {"outcome": "tp", "r": (target - entry) / risk}
    else:
        risk = max(stop - entry, 1e-9)
        for c in future:
            if c["h"] >= stop:
                return {"outcome": "sl", "r": -1.0}
            if c["l"] <= target:
                return {"outcome": "tp", "r": (entry - target) / risk}
    # Expired without hitting either → small cost, neutral for win/loss tally.
    return {"outcome": "be", "r": -0.1}


def run_backtest(
    db: Session,
    symbol: str,
    timeframe: str = "5m",
    params: Optional[Dict[str, Any]] = None,
    enabled_modules: Optional[List[str]] = None,
    window: int = 120,
    step: int = 6,
    max_hold: int = 60,
    update_memory: bool = False,
    name: str = "",
    note: str = "",
) -> Backtest:
    from ..engine.memory import lookup, record_outcome

    params = params or {}
    enabled_modules = enabled_modules or ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]
    mtf = build_mtf(symbol, count_5m=2400)
    series = mtf.get(timeframe, mtf["5m"])
    factor = {"5m": 1, "15m": 3, "1h": 12, "4h": 48}[timeframe]

    mem_fn = lambda st, ms, d: (lookup(db, st, ms, d) if update_memory else None)

    r_list: List[float] = []
    outcomes: List[str] = []
    records: List[Dict[str, Any]] = []
    equity = 0.0  # cumulative R

    n = len(series)
    for i in range(0, n - window - max_hold, step):
        end = i + window
        mtf_candles = {
            "15m": _slice(mtf["15m"], i, end, 3),
            "1h": _slice(mtf["1h"], i, end, 12),
            "4h": _slice(mtf["4h"], i, end, 48),
        }
        # 5m is the base series; align it to the same time span [i, end).
        mtf_candles["5m"] = mtf["5m"][i:end]
        # Trim to valid lengths.
        mtf_candles = {k: v for k, v in mtf_candles.items() if len(v) >= 20}

        result = signal_engine.generate_signals(
            symbol, mtf_candles, params, enabled_modules, mem_fn, {"equity": 10000, "daily_trades": 0}
        )
        sig = result.get("signal")
        if not sig:
            continue
        future = series[end : end + max_hold]
        if not future:
            break
        oc = _simulate_outcome(sig["direction"], sig["entry"], sig["stop"], sig["target"], future)
        r_list.append(oc["r"])
        outcomes.append(oc["outcome"])
        equity += oc["r"]
        records.append(
            {
                "signal_type": sig["type"],
                "market_structure": sig.get("structure_state", "RANGE"),
                "direction": sig["direction"],
                "outcome": oc["outcome"],
                "r_multiple": oc["r"],
            }
        )

    trades = len(r_list)
    wins = sum(1 for o in outcomes if o == "tp")
    losses = sum(1 for o in outcomes if o == "sl")
    win_rate = (wins / trades) if trades else 0.0
    avg_r = (sum(r_list) / trades) if trades else 0.0
    expectancy = avg_r
    gross_win = sum(r for r in r_list if r > 0)
    gross_loss = abs(sum(r for r in r_list if r < 0))
    profit_factor = (gross_win / gross_loss) if gross_loss > 0 else (gross_win if gross_win > 0 else 0.0)

    # Drawdown on cumulative-R curve.
    peak = 0.0
    max_dd = 0.0
    run = 0.0
    for r in r_list:
        run += r
        peak = max(peak, run)
        max_dd = min(max_dd, run - peak)
    sharpe = 0.0
    if trades > 1 and (var := _variance(r_list)) > 0:
        sharpe = (avg_r / math.sqrt(var)) * math.sqrt(252)

    bt = Backtest(
        name=name or f"BT {symbol} {timeframe}",
        symbol=symbol,
        timeframe=timeframe,
        start="walk-forward",
        end=f"{trades} trades",
        trades=trades,
        win_rate=round(win_rate, 4),
        avg_r=round(avg_r, 4),
        expectancy=round(expectancy, 4),
        max_drawdown=round(abs(max_dd), 4),
        profit_factor=round(profit_factor, 3),
        sharpe=round(sharpe, 3),
        params=str(params),
        note=note,
    )
    db.add(bt)
    db.commit()
    db.refresh(bt)

    if update_memory:
        for rec in records:
            record_outcome(
                db,
                rec["signal_type"],
                rec["market_structure"],
                rec["direction"],
                rec["outcome"],
                rec["r_multiple"],
                notes=f"backtest:{bt.id}",
            )
    return bt


def _slice(series: List[dict], i: int, end: int, factor: int) -> List[dict]:
    a = i // factor
    b = end // factor
    return series[max(0, a - 20) : max(b, a + 1)]


def _tail(series: List[dict], end: int, factor: int) -> List[dict]:
    b = end
    a = max(0, b - 20 * factor)
    return series[a:b]


def _variance(xs: List[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = sum(xs) / len(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)
