"""Multi-timeframe signal engine.

Gathers analysis from 1h / 4h / 15m / 5m, runs every enabled module per
timeframe, then combines them into ranked candidate signals with a confluence
score. Higher timeframes set the directional *gate*; lower timeframes produce
the *triggers*. The score is adjusted by (a) volume confirmation (Module 6),
(b) multi-timeframe alignment, (c) the market-structure gate (Module 1) and
(d) the agent's MEMORY of past outcomes for this exact signal type.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from ..config import TF_MINUTES
from . import orderblocks, orb, risk, sr_insidebar, structure, vwap, volume
from .indicators import atr

TF_ORDER = ["1h", "4h", "15m", "5m"]


def _approx_atr(candles: List[dict], period: int = 14) -> float:
    s = atr(candles, period)
    return s[-1] or (candles[-1]["h"] - candles[-1]["l"]) or 1.0


def analyze_timeframe(
    candles: List[dict],
    tf: str,
    params: Dict[str, Any],
    enabled: List[str],
) -> Dict[str, Any]:
    tfm = TF_MINUTES.get(tf, 15)
    res: Dict[str, Any] = {"tf": tf}
    res["structure"] = structure.analyze_structure(candles, params)
    res["vwap"] = vwap.analyze_vwap(candles, params)
    res["ob"] = orderblocks.detect_order_blocks(candles, params) if "M5" in enabled else []
    if tf in ("5m", "15m") and "M2" in enabled:
        res["orb"] = orb.analyze_orb(candles, params, tf, tfm)
    else:
        res["orb"] = None
    if "M4" in enabled:
        res["sr"] = sr_insidebar.analyze_sr(candles, params)
    else:
        res["sr"] = None
    # Volume (Module 6) — used by every module.
    orb_bars = res["orb"]["window_bars"] if res["orb"] else 3
    res["volume"] = volume.analyze_volume(candles, params, orb_bars)
    res["candidates"] = _tf_candidates(res, candles)
    return res


def _tf_candidates(res: Dict[str, Any], candles: List[dict]) -> List[Dict[str, Any]]:
    cands: List[Dict[str, Any]] = []
    if not candles:
        return cands
    close = candles[-1]["c"]
    atr_v = _approx_atr(candles)

    # --- ORB (Module 2) ---
    o = res.get("orb")
    if o and o.get("breakout"):
        d = o["breakout"]
        cands.append(
            {
                "type": f"ORB_{d}",
                "direction": d,
                "entry": close,
                "stop": o["stop"],
                "target": o["target"],
                "score": o["score"],
                "atr": atr_v,
                "structure_gate": "TREND",
                "watch": False,
                "tf": res["tf"],
            }
        )

    # --- VWAP pullback / reclaim (Module 3) ---
    v = res["vwap"]
    bias = res["structure"]["bias"]
    if v.get("pullback_setup") and atr_v > 0:
        if bias == 1:
            entry = v["vwap"]
            cands.append(
                _mk("VWAP_pullback_long", "long", entry, entry - atr_v, entry + 2 * atr_v, v["score"], atr_v, "TREND", res["tf"])
            )
        elif bias == -1:
            entry = v["vwap"]
            cands.append(
                _mk("VWAP_pullback_short", "short", entry, entry + atr_v, entry - 2 * atr_v, v["score"], atr_v, "TREND", res["tf"])
            )
    if v.get("reclaim_setup") and atr_v > 0:
        d = "long" if close > v["vwap"] else "short"
        stop = (close - atr_v) if d == "long" else (close + atr_v)
        target = (close + 2 * atr_v) if d == "long" else (close - 2 * atr_v)
        cands.append(_mk(f"VWAP_reclaim_{d}", d, close, stop, target, v["score"], atr_v, "RANGE", res["tf"]))

    # --- Inside-bar retest (Module 4) ---
    sr = res.get("sr")
    if sr and sr.get("inside_bar", {}).get("retest") and atr_v > 0:
        d = "long" if bias >= 0 else "short"
        stop = (close - atr_v) if d == "long" else (close + atr_v)
        target = (close + 2 * atr_v) if d == "long" else (close - 2 * atr_v)
        cands.append(_mk(f"IB_retest_{d}", d, close, stop, target, sr["score"], atr_v, "RANGE", res["tf"]))

    # --- Order blocks (Module 5) — WATCH only ---
    for ob in res.get("ob") or []:
        d = "long" if ob["direction"] == "up" else "short"
        mid = (ob["price_low"] + ob["price_high"]) / 2
        rng = max(ob["price_high"] - ob["price_low"], atr_v)
        stop = ob["price_low"] if d == "long" else ob["price_high"]
        target = mid + 2 * rng if d == "long" else mid - 2 * rng
        cands.append(
            {
                "type": "OB_watch",
                "direction": d,
                "entry": mid,
                "stop": stop,
                "target": target,
                "score": round(ob["strength"] * 2, 2),
                "atr": atr_v,
                "structure_gate": "ANY",
                "watch": True,
                "tf": res["tf"],
                "zone": ob,
            }
        )
    return cands


def _mk(type_, direction, entry, stop, target, score, atr_v, gate, tf):
    return {
        "type": type_,
        "direction": direction,
        "entry": entry,
        "stop": stop,
        "target": target,
        "score": score,
        "atr": atr_v,
        "structure_gate": gate,
        "watch": False,
        "tf": tf,
    }


def combine_mtf(
    analyses: List[Dict[str, Any]],
    params: Dict[str, Any],
    memory_fn: Callable[[str, str, str], Optional[Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    bias_by_tf = {a["tf"]: a["structure"]["bias"] for a in analyses}
    long_tfs = [tf for tf, b in bias_by_tf.items() if b == 1]
    short_tfs = [tf for tf, b in bias_by_tf.items() if b == -1]
    min_aligned = int(params.get("mtf_min_aligned", 2))

    candidates: List[Dict[str, Any]] = []
    for a in analyses:
        for c in a.get("candidates", []):
            c = dict(c)
            aligned = long_tfs if c["direction"] == "long" else short_tfs
            score = float(c.get("score", 0))
            score += 1.5  # a valid price-action setup exists
            vol = a["volume"]
            if vol["confirmed"]:
                score += 1.0
            if vol["orb_volume_confirmed"]:
                score += 1.0
            if len(aligned) >= min_aligned:
                score += 1.5
            else:
                score -= 1.0  # counter-trend setups underperform ~10%
            state = a["structure"]["state"]
            gate = c.get("structure_gate", "ANY")
            if gate == "TREND" and state not in ("UPTREND", "DOWNTREND"):
                score -= 2.0
            if gate == "RANGE" and state not in ("RANGE",):
                score -= 0.5
            mem = memory_fn(c["type"], state, c["direction"])
            if mem and mem.get("total", 0) >= 5:
                wr = (mem["wins"] / mem["total"]) if mem["total"] else 0.5
                if wr < 0.4:
                    score -= 3.0  # historically failing → suppress
                elif wr > 0.6:
                    score += 1.0
                score += min(1.0, mem.get("expectancy", 0.0))
            c["confluence_score"] = round(score, 2)
            c["alignment_tfs"] = aligned
            c["structure_state"] = state
            c["memory"] = mem
            candidates.append(c)

    candidates.sort(key=lambda x: -x["confluence_score"])
    return candidates


def generate_signals(
    symbol: str,
    mtf_candles: Dict[str, List[dict]],
    params: Dict[str, Any],
    enabled_modules: List[str],
    memory_fn: Callable[[str, str, str], Optional[Dict[str, Any]]],
    account: Dict[str, Any],
) -> Dict[str, Any]:
    analyses: List[Dict[str, Any]] = []
    for tf in TF_ORDER:
        if tf in mtf_candles and mtf_candles[tf]:
            analyses.append(analyze_timeframe(mtf_candles[tf], tf, params, enabled_modules))

    candidates = combine_mtf(analyses, params, memory_fn)

    built: List[Dict[str, Any]] = []
    for c in candidates:
        price = c.get("entry") or 0.0
        atr_v = c.get("atr") or 0.0
        atr_pct = (atr_v / price) if price > 0 else 1.0
        ctx = {
            "equity": float(account.get("equity", 10000.0)),
            "daily_trades": int(account.get("daily_trades", 0)),
            "atr_pct": atr_pct,
        }
        rc = risk.risk_check(c, params, ctx)
        c["risk"] = rc
        c["symbol"] = symbol
        built.append(c)

    # Primary actionable signal = top non-watch candidate that passes risk.
    primary = next(
        (c for c in built if not c.get("watch") and c["risk"]["allowed"]), None
    )
    return {
        "symbol": symbol,
        "analyses": analyses,
        "candidates": built,
        "signal": primary,
    }
