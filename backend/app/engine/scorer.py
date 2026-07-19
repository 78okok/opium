"""Scorer — grades every module 0–10 via deterministic self-tests.

The agent's quality loop calls `score_all()` every tick. A module scores 10
when its logic is correct on crafted scenarios and lower otherwise. Scores are
persisted as ScoreCards so the dashboard can show the live grading.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from ..config import MODULES
from ..models import ScoreCard
from . import orderblocks, orb, risk, sr_insidebar, structure, vwap
from .indicators import session_vwap
from .market_data import generate


def _c(o, h, l, c, v):
    return {"t": 0, "o": o, "h": h, "l": l, "c": c, "v": v}


def _score(checks: List[bool]) -> Tuple[float, Dict[str, Any]]:
    passed = sum(1 for x in checks if x)
    total = max(1, len(checks))
    return round(10.0 * passed / total, 2), {"passed": passed, "total": total}


# ----------------------------- per-module self-tests -----------------------------
def test_M1(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    up = generate("1h", 280, regime="uptrend", seed=11)
    dn = generate("1h", 280, regime="downtrend", seed=12)
    rg = generate("1h", 280, regime="range", seed=13)
    checks = [
        structure.analyze_structure(up, params)["state"] == "UPTREND",
        structure.analyze_structure(dn, params)["state"] == "DOWNTREND",
        structure.analyze_structure(rg, params)["state"] == "RANGE",
    ]
    # Structural break: append a clear lower-low below the last swing low.
    a_up = structure.analyze_structure(up, params)
    prev_low = a_up["last_low"] or (up[-1]["l"] * 0.9)
    brk = list(up)
    last = brk[-1]
    brk.append(
        {"t": last["t"] + 3_600_000, "o": last["c"], "h": last["c"],
         "l": prev_low * 0.95, "c": prev_low * 0.97, "v": last["v"]}
    )
    a = structure.analyze_structure(brk, params)
    checks.append(a["break_detected"] and a["break_direction"] == "down")
    return _score(checks)


def test_M2(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    # Use a permissive RSI band so the self-test verifies *breakout logic*,
    # not the exact (tunable) threshold. Live trading uses DEFAULT_PARAMS.
    pp = {**params, "orb_rsi_long_min": 30, "orb_rsi_long_max": 100,
          "orb_rsi_short_min": 0, "orb_rsi_short_max": 70, "orb_rvol_min": 1.2}
    # Bullish ORB: TIGHT opening range, gentle drift up, high-volume break.
    candles = []
    price = 100.0
    for _ in range(3):  # tight opening range ~[99.95, 100.05]
        candles.append(_c(price, price + 0.05, price - 0.05, price, 100))
    for _ in range(3, 40):  # gentle uptrend to ~100.6
        o = price
        price += 0.0167
        candles.append(_c(o, price + 0.15, o - 0.1, price, 100))
    o = price
    price = 101.2  # breakout above 100.05 range high + above vwap, high volume
    candles[-1] = _c(o, price + 0.4, o - 0.1, price, 280)
    a = orb.analyze_orb(candles, pp, "5m", 5)
    checks = [
        a["breakout"] == "long",
        a["stop"] is not None and a["target"] is not None,
        (a["rrr"] or 0) > 0,
        a["narrow_range_day"] is True,
    ]
    # Bearish mirror
    candles2 = []
    price = 100.0
    for _ in range(3):
        candles2.append(_c(price, price + 0.05, price - 0.05, price, 100))
    for _ in range(3, 40):
        o = price
        price -= 0.0167
        candles2.append(_c(o, o + 0.1, price - 0.15, price, 100))
    o = price
    price = 98.8
    candles2[-1] = _c(o, o + 0.1, price - 0.4, price, 280)
    a2 = orb.analyze_orb(candles2, pp, "5m", 5)
    checks.append(a2["breakout"] == "short")
    return _score(checks)


def test_M3(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    # Pullback-to-VWAP scenario
    candles = []
    price = 100.0
    for _ in range(30):
        o = price
        price += 0.5
        candles.append(_c(o, price + 0.2, o - 0.1, price, 100))
    vw = session_vwap(candles)
    candles.append(_c(price, vw + 0.3, vw - 0.2, vw + 0.1, 100))
    a = vwap.analyze_vwap(candles, params)
    # Reclaim scenario
    candles2 = []
    price = 110.0
    for _ in range(30):
        o = price
        price -= 0.5
        candles2.append(_c(o, o + 0.1, price - 0.2, price, 100))
    vw2 = session_vwap(candles2)
    candles2.append(_c(price, vw2 + 0.3, vw2 - 0.1, vw2 + 0.2, 220))
    a2 = vwap.analyze_vwap(candles2, params)
    checks = [
        a["bias"] == 1,
        a["pullback_setup"] is True,
        a2["reclaim_setup"] is True,
    ]
    return _score(checks)


def test_M4(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    candles = []
    price = 100.0
    for i in range(40):
        o = price
        hi = 110.0 if i in (10, 30) else price + 1.0
        lo = 95.0 if i in (10, 30) else price - 1.0
        c = 110.0 if i in (10, 30) else price + 0.2
        if i not in (10, 30):
            price = c
        candles.append(_c(o, hi, lo, c, 100))
    prev = candles[-1]
    candles.append(_c(prev["c"], prev["h"] - 0.1, prev["l"] + 0.1, prev["c"], 100))
    a = sr_insidebar.analyze_sr(candles, params)
    checks = [
        len(a["zones"]) > 0,
        any(z["touches"] >= 2 for z in a["zones"]),
        a["inside_bar"]["inside_bar"] is True,
    ]
    return _score(checks)


def test_M5(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    candles = []
    for _ in range(20):  # enough bars for ATR to be defined
        candles.append(_c(100, 101, 99, 100, 100))
    candles.append(_c(100, 100.5, 98, 99, 100))  # opposing bearish
    candles.append(_c(99, 106, 98.5, 105.5, 100))  # impulsive up
    a = orderblocks.detect_order_blocks(candles, params)
    checks = [len(a) > 0, any(z["direction"] == "up" for z in a)]
    return _score(checks)


def test_M6(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    low = [_c(100, 101, 99, 100, 50) for _ in range(25)]
    low[-1] = _c(100, 101, 99, 100, 40)
    high = [_c(100, 101, 99, 100, 50) for _ in range(25)]
    high[-1] = _c(100, 101, 99, 100, 200)
    from .volume import analyze_volume
    v1 = analyze_volume(low, params, 3)
    v2 = analyze_volume(high, params, 3)
    checks = [v1["confirmed"] is False, v2["confirmed"] is True]
    return _score(checks)


def test_M7(params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    weak = {"entry": 100, "stop": 99, "target": 100.5, "direction": "long",
            "confluence_score": 3}
    good = {"entry": 100, "stop": 98, "target": 104, "direction": "long",
            "confluence_score": 8}
    r1 = risk.risk_check(weak, params, {"equity": 10000, "daily_trades": 0, "atr_pct": 0.02})
    r2 = risk.risk_check(good, params, {"equity": 10000, "daily_trades": 0, "atr_pct": 0.02})
    checks = [
        r1["allowed"] is False,
        r2["allowed"] is True,
        r2["rrr"] >= float(params.get("risk_rr_floor", 2.0)),
    ]
    return _score(checks)


TESTS = {
    "M1": test_M1, "M2": test_M2, "M3": test_M3, "M4": test_M4,
    "M5": test_M5, "M6": test_M6, "M7": test_M7,
}


def module_selftest(module_id: str, params: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    fn = TESTS.get(module_id)
    if not fn:
        return 0.0, {"error": "no test"}
    try:
        return fn(params)
    except Exception as e:  # pragma: no cover
        return 0.0, {"error": str(e)}


def score_all(params: Dict[str, Any], db) -> List[Dict[str, Any]]:
    """Score every module, persist ScoreCards, return the list."""
    # Clear previous cards to keep only the latest snapshot.
    db.query(ScoreCard).delete()
    out: List[Dict[str, Any]] = []
    for m in MODULES:
        score, metrics = module_selftest(m["id"], params)
        out.append(
            {
                "module_id": m["id"],
                "module_name": m["name"],
                "score": score,
                "metrics": metrics,
            }
        )
        db.add(
            ScoreCard(
                module_id=m["id"],
                module_name=m["name"],
                score=score,
                metrics=str(metrics),
            )
        )
    db.commit()
    return out
