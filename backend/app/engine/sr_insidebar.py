"""MODULE 4 — Support/Resistance zones + Inside-Bar consolidation breakouts.

Detects horizontal S/R from swing highs/lows (clustered into zones by touch
count → strength) and flags inside-bar consolidations whose breakout is only
validated on a retest. Includes a session-based confidence multiplier.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .indicators import pivot_swings


def _session_band(timestamp_hour: int) -> str:
    """Map an hour-of-day (UTC) into a trading session label."""
    if 0 <= timestamp_hour < 7:
        return "asia"
    if 7 <= timestamp_hour < 12:
        return "london"
    if 12 <= timestamp_hour < 16:
        return "newyork"
    if 16 <= timestamp_hour < 20:
        return "london_close"
    return "off"


def detect_sr_zones(candles: List[dict], params: Dict[str, Any]) -> List[Dict[str, Any]]:
    lookback = int(params.get("sr_lookback", 200))
    min_touches = int(params.get("sr_min_touches", 2))
    data = candles[-lookback:] if len(candles) > lookback else list(candles)
    highs, lows = pivot_swings(data, int(params.get("structure_pivot_bars", 2)))

    zones: List[Dict[str, Any]] = []

    def _cluster(points, kind):
        pts = sorted(points, key=lambda p: p["price"])
        bucket: List[dict] = []
        for p in pts:
            if not bucket:
                bucket = [p]
            elif abs(p["price"] - bucket[0]["price"]) / bucket[0]["price"] < 0.01:
                bucket.append(p)
            else:
                if len(bucket) >= min_touches:
                    avg = sum(x["price"] for x in bucket) / len(bucket)
                    zones.append(
                        {
                            "kind": kind,
                            "price": round(avg, 6),
                            "touches": len(bucket),
                            "strength": round(min(1.0, len(bucket) / 5.0), 2),
                            "last_i": bucket[-1]["i"],
                        }
                    )
                bucket = [p]
        if bucket and len(bucket) >= min_touches:
            avg = sum(x["price"] for x in bucket) / len(bucket)
            zones.append(
                {
                    "kind": kind,
                    "price": round(avg, 6),
                    "touches": len(bucket),
                    "strength": round(min(1.0, len(bucket) / 5.0), 2),
                    "last_i": bucket[-1]["i"],
                }
            )

    _cluster(highs, "resistance")
    _cluster(lows, "support")
    return sorted(zones, key=lambda z: z["price"])


def detect_inside_bar(candles: List[dict], params: Dict[str, Any]) -> Dict[str, Any]:
    out = {"inside_bar": False, "last_inside": None, "range_broken": False, "retest": False}
    if len(candles) < 3:
        return out
    prev = candles[-2]
    cur = candles[-1]
    is_ib = cur["h"] <= prev["h"] and cur["l"] >= prev["l"]
    if is_ib:
        out["inside_bar"] = True
        out["last_inside"] = {"h": cur["h"], "l": cur["l"]}
        # Range broken if price now trades outside the inside bar's range.
        nxt = candles[-1]
        out["range_broken"] = nxt["c"] > cur["h"] or nxt["c"] < cur["l"]
    # Retest: price returned to the broken inside-bar range after a breakout.
    if len(candles) >= 4:
        ib = candles[-3]
        pb = candles[-4]
        prior_ib = ib["h"] <= pb["h"] and ib["l"] >= pb["l"]
        if prior_ib:
            last = candles[-1]
            out["retest"] = ib["l"] <= last["c"] <= ib["h"]
    return out


def analyze_sr(candles: List[dict], params: Dict[str, Any]) -> Dict[str, Any]:
    conf = params.get("session_confidence", {})
    zones = detect_sr_zones(candles, params)
    ib = detect_inside_bar(candles, params)
    hour = 12
    if candles and "t" in candles[-1] and isinstance(candles[-1]["t"], int):
        hour = (candles[-1]["t"] // 3600_000) % 24
    session = _session_band(hour)
    conf_mult = conf.get(session, 0.8)

    # Does price currently sit on / near a zone?
    close = candles[-1]["c"] if candles else 0.0
    on_zone = None
    for z in zones:
        if abs(close - z["price"]) / z["price"] < 0.002:
            on_zone = z
            break

    score = 0.0
    if zones:
        score += 1.0 * conf_mult
    if ib["inside_bar"]:
        score += 1.0 * conf_mult
    if ib["retest"]:
        score += 1.5 * conf_mult
    if on_zone:
        score += 1.0 * on_zone["strength"]

    return {
        "zones": zones[:10],
        "inside_bar": ib,
        "session": session,
        "session_conf": round(conf_mult, 2),
        "on_zone": on_zone,
        "score": round(score, 2),
    }
