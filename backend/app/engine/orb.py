"""MODULE 2 — Opening Range Breakout (ORB).

Primary intraday entry engine. Defines a range from the first N minutes, then
breaks above/below it with volume/RSI/VWAP/EMA confirmation. Includes the
narrow-range-day flag and measured-move target / ATR stop exit math.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .indicators import (
    atr,
    ema,
    rsi,
    rvol,
    session_vwap,
)


def _window_bars(orb_window_minutes: int, tf_minutes: int) -> int:
    return max(2, round(orb_window_minutes / tf_minutes))


def analyze_orb(
    candles: List[dict],
    params: Dict[str, Any],
    tf: str = "5m",
    tf_minutes: int = 5,
) -> Dict[str, Any]:
    window = int(params.get("orb_window_minutes", 15))
    window_bars = _window_bars(window, tf_minutes)
    rvol_min = float(params.get("orb_rvol_min", 1.5))
    rsi_long_min = float(params.get("orb_rsi_long_min", 55))
    rsi_long_max = float(params.get("orb_rsi_long_max", 70))
    rsi_short_min = float(params.get("orb_rsi_short_min", 30))
    rsi_short_max = float(params.get("orb_rsi_short_max", 45))
    ema_period = int(params.get("orb_ema_period", 20))
    narrow_q = float(params.get("orb_narrow_atr_quantile", 0.33))

    out: Dict[str, Any] = {
        "tf": tf,
        "window_minutes": window,
        "window_bars": window_bars,
        "range_high": None,
        "range_low": None,
        "range_height": None,
        "breakout": None,  # "long" / "short" / None
        "narrow_range_day": False,
        "confirmations": {},
        "atr": None,
        "stop": None,
        "target": None,
        "rrr": None,
        "score": 0.0,
    }

    if len(candles) <= window_bars + 2:
        return out

    open_range = candles[:window_bars]
    rng_high = max(c["h"] for c in open_range)
    rng_low = min(c["l"] for c in open_range)
    rng_height = rng_high - rng_low
    cur = candles[-1]
    close = cur["c"]

    atr_series = atr(candles, 14)
    cur_atr = atr_series[-1] or 0.0
    ema_series = ema([c["c"] for c in candles], ema_period)
    ema_rising = (
        ema_series[-1] is not None
        and ema_series[-2] is not None
        and ema_series[-1] > ema_series[-2]
    )
    rsi_series = rsi([c["c"] for c in candles], 14)
    cur_rsi = rsi_series[-1] or 50.0
    vw = session_vwap(candles)
    rv = rvol([c["v"] for c in candles], int(params.get("rvol_lookback", 20)))

    out.update(
        {
            "range_high": rng_high,
            "range_low": rng_low,
            "range_height": rng_height,
            "atr": cur_atr,
            "vwap": vw,
        }
    )

    # Narrow-range-day flag: opening range small relative to recent ATR.
    if cur_atr > 0 and rng_height < narrow_q * cur_atr * window_bars:
        out["narrow_range_day"] = True

    confirm = {
        "rvol_ok": rv >= rvol_min,
        "ema_rising": ema_rising,
        "price_above_vwap": close > vw,
        "price_below_vwap": close < vw,
        "rsi_in_zone": False,
        "rvol_value": round(rv, 2),
        "rsi_value": round(cur_rsi, 1),
    }

    breakout = None
    if close > rng_high and cur["v"] > 0:
        # Bullish ORB
        if (
            rv >= rvol_min
            and ema_rising
            and close > vw
            and rsi_long_min <= cur_rsi <= rsi_long_max
        ):
            breakout = "long"
            confirm["rsi_in_zone"] = True
    elif close < rng_low and cur["v"] > 0:
        if (
            rv >= rvol_min
            and (not ema_rising)
            and close < vw
            and rsi_short_min <= cur_rsi <= rsi_short_max
        ):
            breakout = "short"
            confirm["rsi_in_zone"] = True

    out["breakout"] = breakout
    out["confirmations"] = confirm

    if breakout == "long":
        stop = rng_low - 0.7 * cur_atr
        target = close + rng_height  # measured move
        out["stop"] = stop
        out["target"] = target
        out["rrr"] = (target - close) / max(close - stop, 1e-9)
    elif breakout == "short":
        stop = rng_high + 0.7 * cur_atr
        target = close - rng_height
        out["stop"] = stop
        out["target"] = target
        out["rrr"] = (close - target) / max(stop - close, 1e-9)

    # Component score: each satisfied confirmation adds weight.
    score = 0.0
    if breakout:
        score += 3.0
        score += 1.0 if confirm["rvol_ok"] else 0.0
        score += 1.0 if confirm["price_above_vwap"] or confirm["price_below_vwap"] else 0.0
        score += 1.0 if confirm["ema_rising"] or breakout == "short" else 0.0
        score += 1.0 if confirm["rsi_in_zone"] else 0.0
        score += 1.0 if out["narrow_range_day"] else 0.0
    out["score"] = round(score, 2)
    return out
