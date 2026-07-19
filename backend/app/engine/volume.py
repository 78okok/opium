"""MODULE 6 — Universal Volume / Algo-Confirmation filter.

A shared utility used by EVERY other module. No price-action pattern may fire
without volume confirmation — RVOL is a non-negotiable gate variable.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .indicators import avg_volume, rvol


def analyze_volume(
    candles: List[dict],
    params: Dict[str, Any],
    opening_range_bars: int = 3,
) -> Dict[str, Any]:
    lookback = int(params.get("rvol_lookback", 20))
    gate = float(params.get("rvol_min_gate", 1.2))
    vols = [c["v"] for c in candles]
    rv = rvol(vols, lookback)
    confirmed = rv >= gate

    # Breakout volume confirmation: last bar volume vs average of the opening
    # range candles. 1.5× increases win rate by 8-12% in the literature.
    orb_vol = 1.0
    if len(candles) > opening_range_bars:
        avg_open = avg_volume(vols[: opening_range_bars + 1], opening_range_bars)
        last_v = candles[-1]["v"]
        orb_vol = (last_v / avg_open) if avg_open > 0 else 1.0

    return {
        "rvol": round(rv, 2),
        "gate": gate,
        "confirmed": confirmed,  # RVOL gate passed?
        "orb_volume_mult": round(orb_vol, 2),
        "orb_volume_confirmed": orb_vol >= 1.5,
        "score": round((2.0 if confirmed else 0.0) + (1.0 if orb_vol >= 1.5 else 0.0), 2),
    }
