"""Market-data router: synthetic but deterministic candles + symbol prices.

This is the simulated feed the whole app runs on. Swap `build_mtf` for a real
exchange/websocket provider to go live without touching the engine.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..engine.indicators import session_vwap_series
from ..engine.market_data import build_mtf, last_price, regime_from_symbol
from ..models import Symbol

router = APIRouter(prefix="/api/market", tags=["market"])


@router.get("/candles")
def candles(
    symbol: str = Query("BTCUSDT"),
    tf: str = Query("15m"),
    count: int = Query(200, ge=10, le=1000),
    regime: Optional[str] = Query(None),
) -> Dict[str, Any]:
    mtf = build_mtf(symbol, regime, count_5m=2400)
    series = mtf.get(tf, mtf["5m"])[-count:]
    vw = session_vwap_series(series)
    return {
        "symbol": symbol,
        "tf": tf,
        "candles": series,
        "vwap": [round(x, 6) for x in vw],
    }


@router.get("/symbols")
def symbols(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(Symbol).order_by(Symbol.symbol).all()
    out = []
    for s in rows:
        try:
            price = last_price(s.symbol)
        except Exception:
            price = 0.0
        out.append(
            {
                "symbol": s.symbol,
                "name": s.name,
                "regime": regime_from_symbol(s.symbol),
                "last_price": round(price, 4),
                "is_active": s.is_active,
            }
        )
    return out
