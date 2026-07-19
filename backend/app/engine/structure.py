"""MODULE 1 — Market Structure Detection.

Runs first, always. Detects swing highs/lows via fractal pivots and classifies
the market as UPTREND / DOWNTREND / RANGE. Also flags structural breaks (the
first lower-low in an uptrend, the first higher-high in a downtrend).
"""
from __future__ import annotations

from typing import Any, Dict, List

from .indicators import pivot_swings


def analyze_structure(candles: List[dict], params: Dict[str, Any]) -> Dict[str, Any]:
    n = int(params.get("structure_pivot_bars", 2))
    highs, lows = pivot_swings(candles, n)

    result: Dict[str, Any] = {
        "state": "RANGE",
        "bias": 0,  # +1 bullish, -1 bearish, 0 neutral
        "swings_high": highs,
        "swings_low": lows,
        "break_detected": False,
        "break_direction": None,
        "last_high": highs[-1]["price"] if highs else None,
        "last_low": lows[-1]["price"] if lows else None,
        "swing_count": len(highs) + len(lows),
    }

    if len(highs) >= 2 and len(lows) >= 2:
        hh = highs[-1]["price"] > highs[-2]["price"]
        hl = lows[-1]["price"] > lows[-2]["price"]
        lh = highs[-1]["price"] < highs[-2]["price"]
        ll = lows[-1]["price"] < lows[-2]["price"]

        if hh and hl:
            result["state"] = "UPTREND"
            result["bias"] = 1
        elif lh and ll:
            result["state"] = "DOWNTREND"
            result["bias"] = -1

        # Structural break — detected in REAL TIME. The most recent bar is not
        # yet a confirmed fractal (needs N bars after it), so compare the
        # recent N-bar extreme against the last *confirmed* swing extreme:
        #   * a fresh lower-low vs the prior swing low breaks an uptrend
        #   * a fresh higher-high vs the prior swing high breaks a downtrend
        window = candles[-(2 * n + 1):]
        recent_low = min(c["l"] for c in window)
        recent_high = max(c["h"] for c in window)
        prior_low = lows[-1]["price"]
        prior_high = highs[-1]["price"]
        if recent_low < prior_low - 1e-9:
            result["break_detected"] = True
            result["break_direction"] = "down"
        elif recent_high > prior_high + 1e-9:
            result["break_detected"] = True
            result["break_direction"] = "up"

    return result
