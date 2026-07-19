"""Auto-improvement engine.

Runs every tick of the quality loop. For any module scoring below the 9/10
target it searches a small parameter grid (using the scorer's self-tests as the
objective) and applies the best improvement. It also reads the agent's MEMORY
of past signal outcomes and, when a specific signal type keeps failing, applies
a targeted rule-based tweak and records the *why* in the improvement log. This
is the "analyze why it failed, then upgrade the strategy" behaviour.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from ..config import MODULES
from ..models import EngineState, ImprovementLog
from . import scorer
from .memory import failing_types


# Parameter search space per module (values tried during tuning).
PARAM_SEARCH: Dict[str, Dict[str, List[float]]] = {
    "M1": {"structure_pivot_bars": [1, 2, 3]},
    "M2": {"orb_rvol_min": [1.3, 1.5, 1.7], "orb_rsi_long_min": [50, 55, 60],
           "orb_rsi_long_max": [65, 70, 75]},
    "M3": {"vwap_reclaim_volume_mult": [1.2, 1.3, 1.5]},
    "M4": {"sr_min_touches": [1, 2, 3]},
    "M5": {"ob_impulse_mult": [1.2, 1.5, 2.0]},
    "M6": {"rvol_min_gate": [1.1, 1.2, 1.3]},
    "M7": {"risk_min_confluence": [5, 6, 7], "risk_rr_floor": [1.5, 2.0, 2.5]},
}


def _round_params(params: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(params)
    for k, v in list(out.items()):
        if isinstance(v, float):
            out[k] = round(v, 4)
    return out


def _tune_module(module_id: str, params: Dict[str, Any], current_score: float):
    """Return (improved_params_delta, new_score) for the best grid trial."""
    best = current_score
    best_delta: Dict[str, float] = {}
    for pname, values in PARAM_SEARCH.get(module_id, {}).items():
        for val in values:
            cand = dict(params)
            cand[pname] = val
            sc, _ = scorer.module_selftest(module_id, cand)
            if sc > best + 0.05:
                best = sc
                best_delta = {pname: val}
    return best_delta, best


def improve(params: Dict[str, Any], db, target: float = 9.0) -> Dict[str, Any]:
    params = _round_params(params)
    scores = scorer.score_all(params, db)
    score_map = {s["module_id"]: s["score"] for s in scores}
    new_params = dict(params)
    logs: List[str] = []
    improved_any = False

    # --- (1) Self-test driven parameter tuning ---
    for s in scores:
        mid = s["module_id"]
        if s["score"] < target:
            delta, new_sc = _tune_module(mid, new_params, s["score"])
            if delta:
                for k, v in delta.items():
                    new_params[k] = v
                db.add(
                    ImprovementLog(
                        module_id=mid,
                        module_name=next(m["name"] for m in MODULES if m["id"] == mid),
                        action="tune",
                        before_score=s["score"],
                        after_score=new_sc,
                        change_summary=json.dumps(delta),
                        reason=(
                            f"Self-test score {s['score']} < target {target}; "
                            f"grid search found params that raise it to {new_sc}."
                        ),
                    )
                )
                logs.append(f"{mid}: tuned {delta} ({s['score']}→{new_sc})")
                improved_any = True
            else:
                db.add(
                    ImprovementLog(
                        module_id=mid,
                        module_name=next(m["name"] for m in MODULES if m["id"] == mid),
                        action="note",
                        before_score=s["score"],
                        after_score=s["score"],
                        change_summary="{}",
                        reason=(
                            f"Score {s['score']} below target but no parameter "
                            f"grid trial improved it — likely needs more/cleaner "
                            f"training data, not a threshold tweak."
                        ),
                    )
                )
                logs.append(f"{mid}: no param improvement available")

    # --- (2) Memory-driven targeted tweaks ---
    failing = failing_types(db, min_total=6)[:3]
    for f in failing:
        st = f["signal_type"]
        reason = (
            f"Memory: {st} in {f['market_structure']}/{f['direction']} has "
            f"win-rate {f['win_rate']*100:.0f}% over {f['total']} trades "
            f"(expectancy {f['expectancy']:+.2f}R). Tightening its gate."
        )
        delta: Dict[str, float] = {}
        if st.startswith("ORB"):
            new_params["orb_rvol_min"] = min(2.0, new_params.get("orb_rvol_min", 1.5) + 0.1)
            delta = {"orb_rvol_min": new_params["orb_rvol_min"]}
        elif "VWAP" in st:
            new_params["vwap_reclaim_volume_mult"] = min(
                2.0, new_params.get("vwap_reclaim_volume_mult", 1.3) + 0.1
            )
            delta = {"vwap_reclaim_volume_mult": new_params["vwap_reclaim_volume_mult"]}
        elif "IB" in st:
            new_params["sr_min_touches"] = min(4, new_params.get("sr_min_touches", 2) + 1)
            delta = {"sr_min_touches": new_params["sr_min_touches"]}
        else:
            new_params["risk_min_confluence"] = min(
                9.0, new_params.get("risk_min_confluence", 6.0) + 0.5
            )
            delta = {"risk_min_confluence": new_params["risk_min_confluence"]}
        db.add(
            ImprovementLog(
                module_id="M7" if "IB" not in st and "VWAP" not in st and not st.startswith("ORB") else (
                    "M2" if st.startswith("ORB") else ("M3" if "VWAP" in st else "M4")
                ),
                module_name="Risk / Selectivity" if "IB" not in st and "VWAP" not in st and not st.startswith("ORB") else (
                    "Opening Range Breakout" if st.startswith("ORB") else ("VWAP Bias & Bands" if "VWAP" in st else "S/R + Inside Bar")
                ),
                action="memory-tune",
                before_score=score_map.get(
                    "M2" if st.startswith("ORB") else ("M3" if "VWAP" in st else ("M4" if "IB" in st else "M7")), 0
                ),
                after_score=score_map.get(
                    "M2" if st.startswith("ORB") else ("M3" if "VWAP" in st else ("M4" if "IB" in st else "M7")), 0
                ),
                change_summary=json.dumps(delta),
                reason=reason,
            )
        )
        logs.append(f"memory: {reason}")
        improved_any = True

    # --- (3) Persist engine state ---
    state = db.query(EngineState).first()
    if state is None:
        state = EngineState()
        db.add(state)
    state.iteration += 1
    state.params = json.dumps(_round_params(new_params))
    db.commit()

    min_score = min((s["score"] for s in scores), default=0)
    summary = {
        "iteration": state.iteration,
        "min_score": min_score,
        "all_passed": min_score >= target,
        "improved": improved_any,
        "logs": logs,
        "scores": scores,
        "params": new_params,
    }
    return summary
