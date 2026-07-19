"""MODULE 7 — Risk Management & Trade Selectivity.

Hard-coded constraints in the execution layer (not suggestions):
  * max daily trade count cap
  * minimum confluence-score threshold
  * position sizing = 1-2% account risk based on stop distance
  * R:R floor (>= 2:1 by default)
  * ATR-based minimum-volatility gate
"""
from __future__ import annotations

from typing import Any, Dict, List


def position_size(
    equity: float, risk_pct: float, stop_distance: float, price: float
) -> float:
    if stop_distance <= 0 or price <= 0:
        return 0.0
    risk_amount = equity * (risk_pct / 100.0)
    qty = risk_amount / stop_distance
    # Notional in base units; for crypto we size in units of the asset.
    return qty


def risk_check(
    candidate: Dict[str, Any],
    params: Dict[str, Any],
    ctx: Dict[str, Any],
) -> Dict[str, Any]:
    """Evaluate a candidate signal against the risk engine.

    ctx keys: equity, daily_trades (int so far today), atr_pct (optional)
    candidate keys: entry, stop, target, direction, confluence_score
    """
    max_daily = int(params.get("risk_max_daily_trades", 5))
    min_confluence = float(params.get("risk_min_confluence", 6.0))
    risk_pct = float(params.get("risk_per_trade_pct", 1.0))
    rr_floor = float(params.get("risk_rr_floor", 2.0))
    min_atr_pct = float(params.get("risk_min_atr_pct", 0.0))

    entry = candidate.get("entry") or 0.0
    stop = candidate.get("stop") or 0.0
    target = candidate.get("target") or 0.0
    direction = candidate.get("direction", "long")
    conf = float(candidate.get("confluence_score", 0.0))
    equity = float(ctx.get("equity", 10000.0))
    daily = int(ctx.get("daily_trades", 0))
    atr_pct = float(ctx.get("atr_pct", 1.0))

    reasons: List[str] = []
    ok = True

    if daily >= max_daily:
        ok = False
        reasons.append(f"Daily trade cap reached ({daily}/{max_daily})")
    if conf < min_confluence:
        ok = False
        reasons.append(f"Confluence {conf:.1f} < min {min_confluence:.1f}")
    if atr_pct < min_atr_pct:
        ok = False
        reasons.append(f"Volatility too low (ATR% {atr_pct:.3f} < {min_atr_pct:.3f})")

    stop_dist = abs(entry - stop)
    target_dist = abs(target - entry)
    rrr = (target_dist / stop_dist) if stop_dist > 0 else 0.0
    if stop_dist <= 0:
        ok = False
        reasons.append("Invalid stop distance")
    elif rrr < rr_floor:
        ok = False
        reasons.append(f"R:R {rrr:.2f} < floor {rr_floor:.1f}")

    size = position_size(equity, risk_pct, stop_dist, entry) if ok else 0.0
    risk_amount = equity * (risk_pct / 100.0) if ok else 0.0

    if ok:
        reasons.append(f"Passed: conf {conf:.1f}, R:R {rrr:.2f}, risk {risk_pct}%")

    return {
        "allowed": ok,
        "reasons": reasons,
        "size": round(size, 6),
        "risk_amount": round(risk_amount, 2),
        "risk_pct": risk_pct,
        "rrr": round(rrr, 3),
        "stop_distance": round(stop_dist, 6),
    }
