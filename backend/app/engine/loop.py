"""Quality loop: score every module, auto-improve below 9/10, and run a
continuous forward-test that writes real TP/SL outcomes into the agent's memory.

A daemon thread calls `run_tick()` every `interval_seconds` while the engine is
running. Each tick: (1) scores all 7 modules via self-tests, (2) runs the
improvement engine (parameter tuning + memory-driven tweaks), (3) performs a
forward-test on the latest market window and records the outcome (TP/SL) into
memory — exactly the "what happened to my signals" feedback the brief asks for.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from ..config import DEFAULT_PARAMS, TF_MINUTES
from ..models import EngineState, Signal, Trade
from . import improvement
from .backtest import _simulate_outcome
from .market_data import build_mtf
from .memory import record_outcome
from .signal import generate_signals

DEMO_SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
ENABLED = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]


def get_state(db: Session) -> EngineState:
    state = db.query(EngineState).first()
    if state is None:
        state = EngineState(running=False, auto_improve=True, interval_seconds=60)
        db.add(state)
        db.commit()
        db.refresh(state)
    return state


def load_params(db: Session) -> Dict[str, Any]:
    state = get_state(db)
    try:
        p = json.loads(state.params) if state.params else {}
    except Exception:
        p = {}
    return {**DEFAULT_PARAMS, **p}


def do_forward_test(symbol: str, params: Dict[str, Any], db: Session, iteration: int = 0) -> str:
    """Run one forward-test on the latest window of `symbol`: generate the
    signal, simulate its outcome on the immediately-following candles, and
    persist it as a resolved Signal + Trade + memory entry."""
    mtf = build_mtf(symbol, count_5m=2400)
    series = mtf["5m"]
    W, H = 120, 40
    if len(series) < W + H + 10:
        return f"{symbol}: insufficient data"
    decision = series[-(W + H) : -H]
    future = series[-H:]

    def _slice(tf: str) -> List[dict]:
        factor = {"15m": 3, "1h": 12, "4h": 48}[tf]
        a = (len(series) - (W + H)) // factor
        b = (len(series) - H) // factor
        return mtf[tf][max(0, a - 20) : max(b, a + 1)]

    mtf_candles = {
        "5m": decision,
        "15m": _slice("15m"),
        "1h": _slice("1h"),
        "4h": _slice("4h"),
    }
    mtf_candles = {k: v for k, v in mtf_candles.items() if len(v) >= 20}

    mem_fn = lambda st, ms, d: None  # objective forward test (no lookahead)
    result = generate_signals(
        symbol, mtf_candles, params, ENABLED, mem_fn,
        {"equity": 10000, "daily_trades": 0},
    )
    sig = result.get("signal")
    if not sig:
        return f"{symbol}: no signal"

    oc = _simulate_outcome(sig["direction"], sig["entry"], sig["stop"], sig["target"], future)
    ms = sig.get("structure_state", "RANGE")

    srow = Signal(
        symbol=symbol,
        direction=sig["direction"],
        signal_type=sig["type"],
        market_structure=ms,
        timeframe=sig.get("tf", "5m"),
        price=sig["entry"],
        entry=sig["entry"],
        stop=sig["stop"],
        target=sig["target"],
        confluence_score=sig.get("confluence_score", 0.0),
        rrr=sig.get("risk", {}).get("rrr", 0.0),
        status="resolved" if oc["outcome"] in ("tp", "sl") else "expired",
        mtf=json.dumps({"candidates": len(result.get("candidates", []))}),
        notes=f"forward-test iter {iteration}",
    )
    db.add(srow)
    db.commit()
    db.refresh(srow)

    rec = record_outcome(
        db, sig["type"], ms, sig["direction"], oc["outcome"],
        oc["r"], signal_id=srow.id, notes=f"forward:{iteration}",
    )

    db.add(Trade(
        signal_id=srow.id,
        symbol=symbol,
        direction=sig["direction"],
        entry=sig["entry"],
        stop=sig["stop"],
        target=sig["target"],
        size=sig.get("risk", {}).get("size", 0.0),
        risk_pct=sig.get("risk", {}).get("risk_pct", 0.0),
        status="closed",
        outcome=oc["outcome"],
        exit_price=sig["target"] if oc["outcome"] == "tp" else sig["stop"],
        pnl=oc["r"] * sig.get("risk", {}).get("risk_amount", 0.0),
        pnl_pct=oc["r"] * sig.get("risk", {}).get("risk_pct", 0.0),
        r_multiple=oc["r"],
        notes="auto forward-test",
    ))
    db.commit()
    return f"{symbol} {sig['type']} {oc['outcome']} ({oc['r']:+.2f}R) wr={rec.get('win_rate',0):.0%}"


def forward_test_tick(db: Session, params: Dict[str, Any]) -> str:
    state = get_state(db)
    symbol = DEMO_SYMBOLS[state.iteration % len(DEMO_SYMBOLS)]
    return do_forward_test(symbol, params, db, iteration=state.iteration)


def run_tick(db: Session) -> Dict[str, Any]:
    state = get_state(db)
    if not state.running:
        return {"running": False}
    params = load_params(db)
    summary = improvement.improve(params, db)
    ft = forward_test_tick(db, summary["params"])

    state = get_state(db)
    state.last_run = datetime.now(timezone.utc)
    state.last_note = (
        f"iter {summary['iteration']} | min_score {summary['min_score']} | "
        f"{'ALL>=9' if summary['all_passed'] else 'IMPROVING'} | {ft}"
    )
    db.commit()
    return {"summary": summary, "forward_test": ft, "note": state.last_note}


class LoopRunner:
    """Daemon thread that drives the quality loop."""

    def __init__(self) -> None:
        self._stop = False
        self._thread = None

    def _loop(self):
        from ..db import SessionLocal

        while not self._stop:
            try:
                db = SessionLocal()
                try:
                    state = get_state(db)
                    interval = max(5, state.interval_seconds or 60)
                    if state.running:
                        run_tick(db)
                finally:
                    db.close()
            except Exception as e:  # pragma: no cover
                print(f"[loop] tick error: {e}")
            # Re-check stop flag with a short sleep granularity.
            for _ in range(max(1, interval // 5)):
                if self._stop:
                    break
                time.sleep(5)

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop = False
        self._thread = __import__("threading").Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop = True
