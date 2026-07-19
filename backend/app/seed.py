"""Seed demo data so the app feels alive on first load.

Creates an admin user, symbols, a default MTF strategy, score-cards, a few
real engine-generated signals + trades written into memory, two backtests, S/R
& order-block levels, and starts the engine loop running. Idempotent.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from . import security
from .config import DEFAULT_PARAMS
from .engine import scorer
from .engine.backtest import _simulate_outcome, run_backtest
from .engine.market_data import build_mtf
from .engine.memory import record_outcome
from .engine.orderblocks import detect_order_blocks
from .engine.signal import generate_signals
from .engine.sr_insidebar import detect_sr_zones
from .models import (
    Backtest,
    EngineState,
    Level,
    Signal,
    Strategy,
    Symbol,
    Trade,
    User,
)

ENABLED = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]
SYMBOLS = [
    ("BTCUSDT", "Bitcoin", "BTC", "USDT"),
    ("ETHUSDT", "Ethereum", "ETH", "USDT"),
    ("SOLUSDT", "Solana", "SOL", "USDT"),
    ("BNBUSDT", "BNB", "BNB", "USDT"),
    ("XRPUSDT", "XRP", "XRP", "USDT"),
]


def _seed_signal_history(db: Session, params: Dict[str, Any], per_symbol: int = 6) -> None:
    """Walk several windows per symbol, run the engine, and persist every
    actionable signal as a resolved Signal + Trade + memory entry — so the app
    opens with a realistic, populated history."""
    for sym in [s[0] for s in SYMBOLS]:
        mtf = build_mtf(sym, count_5m=2400)
        series = mtf["5m"]
        W, H = 120, 40
        if len(series) < W + H + 10:
            continue
        made = 0
        for i in range(0, len(series) - W - H, 30):
            end = i + W
            decision = series[i:end]
            future = series[end : end + H]
            if len(future) < H:
                break

            def _slice(tf: str):
                factor = {"15m": 3, "1h": 12, "4h": 48}[tf]
                a = i // factor
                b = end // factor
                return mtf[tf][max(0, a - 20) : max(b, a + 1)]

            mc = {
                "5m": decision,
                "15m": _slice("15m"),
                "1h": _slice("1h"),
                "4h": _slice("4h"),
            }
            mc = {k: v for k, v in mc.items() if len(v) >= 20}
            res = generate_signals(
                sym, mc, params, ENABLED, lambda *a: None,
                {"equity": 10000, "daily_trades": 0},
            )
            sig = res.get("signal")
            if not sig:
                continue
            oc = _simulate_outcome(sig["direction"], sig["entry"], sig["stop"], sig["target"], future)
            ms = sig.get("structure_state", "RANGE")
            srow = Signal(
                symbol=sym, direction=sig["direction"], signal_type=sig["type"],
                market_structure=ms, timeframe=sig.get("tf", "5m"),
                price=sig["entry"], entry=sig["entry"], stop=sig["stop"], target=sig["target"],
                confluence_score=sig.get("confluence_score", 0.0),
                rrr=sig.get("risk", {}).get("rrr", 0.0), status="resolved",
                mtf=json.dumps({"candidates": len(res.get("candidates", []))}),
                notes="seed forward-test",
            )
            db.add(srow)
            db.commit()
            db.refresh(srow)
            record_outcome(
                db, sig["type"], ms, sig["direction"], oc["outcome"], oc["r"],
                signal_id=srow.id, notes="seed",
            )
            db.add(Trade(
                signal_id=srow.id, symbol=sym, direction=sig["direction"],
                entry=sig["entry"], stop=sig["stop"], target=sig["target"],
                size=sig.get("risk", {}).get("size", 0.0),
                risk_pct=sig.get("risk", {}).get("risk_pct", 0.0),
                status="closed", outcome=oc["outcome"],
                exit_price=sig["target"] if oc["outcome"] == "tp" else sig["stop"],
                pnl=oc["r"] * sig.get("risk", {}).get("risk_amount", 0.0),
                pnl_pct=oc["r"] * sig.get("risk", {}).get("risk_pct", 0.0),
                r_multiple=oc["r"], notes="seed",
            ))
            db.commit()
            made += 1
            if made >= per_symbol:
                break


def seed(db: Session) -> bool:
    if db.query(User).first():
        return False

    h, s = security.hash_password("admin1234")
    admin = User(email="admin@opium.ai", name="Opium Admin", password_hash=h,
                 password_salt=s, is_admin=True)
    db.add(admin)
    db.commit()
    db.refresh(admin)

    for sym in SYMBOLS:
        db.add(Symbol(symbol=sym[0], name=sym[1], base=sym[2], quote=sym[3]))
    db.commit()

    strategy = Strategy(
        name="Opium Core — MTF Price Action",
        description=(
            "Default multi-timeframe price-action agent: structure (1h/4h) gates, "
            "ORB + VWAP + S/R triggers on 15m/5m, volume-confirmed, risk-gated."
        ),
        is_active=True,
        enabled_modules="M1,M2,M3,M4,M5,M6,M7",
        params="{}",
        user_id=admin.id,
    )
    db.add(strategy)
    db.commit()
    db.refresh(strategy)

    # Score-cards so the dashboard is populated immediately.
    scorer.score_all(DEFAULT_PARAMS, db)

    # Engine-generated demo signals → trades → memory (real walk-forward).
    _seed_signal_history(db, DEFAULT_PARAMS, per_symbol=6)

    # Two backtests (one writes into memory so the memory page has history).
    run_backtest(db, "BTCUSDT", "5m", DEFAULT_PARAMS, ENABLED,
                 update_memory=True, name="BTC 5m — build", note="seed backtest")
    bt2 = run_backtest(db, "ETHUSDT", "15m", DEFAULT_PARAMS, ENABLED,
                       update_memory=False, name="ETH 15m — verification", note="seed backtest")
    db.add(bt2)
    db.commit()

    # S/R + order-block levels from real BTC 1h analysis.
    btc_1h = build_mtf("BTCUSDT", count_5m=2400)["1h"]
    for z in detect_sr_zones(btc_1h, DEFAULT_PARAMS)[:4]:
        db.add(Level(
            symbol="BTCUSDT", kind=z["kind"],
            price_low=round(z["price"] * 0.999, 4),
            price_high=round(z["price"] * 1.001, 4),
            strength=z["strength"], touches=z["touches"], timeframe="1h",
            notes="auto-detected S/R",
        ))
    for o in detect_order_blocks(btc_1h, DEFAULT_PARAMS)[:2]:
        db.add(Level(
            symbol="BTCUSDT", kind="order_block",
            price_low=o["price_low"], price_high=o["price_high"],
            strength=o["strength"], touches=1, timeframe="1h",
            notes="auto-detected order block",
        ))
    db.commit()

    # Engine loop ON by default — scores & improves every minute.
    db.add(EngineState(running=True, auto_improve=True, interval_seconds=60))
    db.commit()
    return True
