"""MODULE 5 — Order Blocks / Institutional Footprint (advanced layer).

Flags the last *opposing* candle before an impulsive Break-of-Structure (BOS)
move and stores that zone as a high-probability re-entry "watch" level. Per the
brief this is a WATCH alert, not an auto-entry.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .indicators import atr


def detect_order_blocks(candles: List[dict], params: Dict[str, Any]) -> List[Dict[str, Any]]:
    if len(candles) < 5:
        return []
    atr_series = atr(candles, 14)
    cur_atr = atr_series[-1] or 0.0
    if cur_atr <= 0:
        return []

    impulse_mult = float(params.get("ob_impulse_mult", 1.5))  # candle body must exceed this×ATR
    zones: List[Dict[str, Any]] = []
    last_opposing: Dict[str, Any] | None = None

    for k in range(1, len(candles)):
        c = candles[k]
        body = abs(c["c"] - c["o"])
        direction = "up" if c["c"] > c["o"] else ("down" if c["c"] < c["o"] else None)
        # Track the most recent opposing candle.
        if direction == "up":
            last_opposing = {"kind": "bearish", "i": k - 1, **candles[k - 1]}
        elif direction == "down":
            last_opposing = {"kind": "bullish", "i": k - 1, **candles[k - 1]}

        is_impulse = body > impulse_mult * cur_atr
        if is_impulse and last_opposing is not None:
            # For an up-impulse, the relevant order block is the last bearish
            # (opposing) candle sitting below; for down-impulse, the last bullish.
            if (direction == "up" and last_opposing["kind"] == "bearish") or (
                direction == "down" and last_opposing["kind"] == "bullish"
            ):
                zones.append(
                    {
                        "kind": "order_block",
                        "direction": direction,  # direction of the impulsive move
                        "price_low": last_opposing["l"],
                        "price_high": last_opposing["h"],
                        "origin_i": last_opposing["i"],
                        "bos_i": k,
                        "strength": round(min(1.0, body / (cur_atr * 3)), 2),
                    }
                )
                last_opposing = None  # consume so we don't double-count immediately

    # De-duplicate overlapping zones, keep strongest.
    uniq: List[Dict[str, Any]] = []
    for z in sorted(zones, key=lambda x: -x["strength"]):
        if any(
            abs(z["price_low"] - u["price_low"]) / u["price_low"] < 0.003 for u in uniq
        ):
            continue
        uniq.append(z)
    return uniq[:8]
