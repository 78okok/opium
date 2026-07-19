"""MODULE 3 — VWAP Bias & Bands.

Session VWAP plus ±1σ / ±2σ bands. Used as a directional bias gate, not a
standalone reversal signal. Detects pullback-to-VWAP continuation setups and
VWAP-reclaim reversals.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .indicators import rvol, session_vwap_bands


def analyze_vwap(candles: List[dict], params: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "vwap": None,
        "std": None,
        "band_plus_1": None,
        "band_minus_1": None,
        "band_plus_2": None,
        "band_minus_2": None,
        "bias": 0,  # +1 above (support), -1 below (resistance), 0 neutral
        "zscore": 0.0,
        "extended": False,  # at/beyond 2σ
        "pullback_setup": False,
        "reclaim_setup": False,
        "score": 0.0,
    }
    if len(candles) < 5:
        return out

    vwap, std, p1, m1, p2, m2 = session_vwap_bands(candles)
    close = candles[-1]["c"]
    prev = candles[-2]["c"]
    z = (close - vwap) / std if std > 0 else 0.0

    bias = 1 if close > vwap else (-1 if close < vwap else 0)
    extended = abs(z) >= 2.0
    rv = rvol([c["v"] for c in candles], int(params.get("rvol_lookback", 20)))
    reclaim_vol = float(params.get("vwap_reclaim_volume_mult", 1.3))

    # Pullback-to-VWAP continuation: prior close above vwap, now reverted near
    # it (within 0.3% / or between vwap and recent low) and not extended.
    pullback = (
        bias == 1
        and prev > vwap
        and close <= vwap * 1.003
        and close >= vwap * 0.997
        and not extended
    )
    # Reclaim reversal: prior close below vwap, now above, with volume spike.
    reclaim = prev < vwap and close > vwap and rv >= reclaim_vol

    out.update(
        {
            "vwap": round(vwap, 6),
            "std": round(std, 6),
            "band_plus_1": round(p1, 6),
            "band_minus_1": round(m1, 6),
            "band_plus_2": round(p2, 6),
            "band_minus_2": round(m2, 6),
            "bias": bias,
            "zscore": round(z, 3),
            "extended": extended,
            "pullback_setup": pullback,
            "reclaim_setup": reclaim,
            "rvol": round(rv, 2),
        }
    )

    score = 0.0
    if bias != 0:
        score += 1.5
    if pullback:
        score += 2.0
    if reclaim:
        score += 2.5
    if extended:
        score += 0.5
    out["score"] = round(score, 2)
    return out
