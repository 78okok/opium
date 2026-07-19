"""The agent's MEMORY.

Persists the outcome of every resolved signal — both from backtests and from
live/forward testing — keyed by (signal_type, market_structure, direction).
Before firing a new signal the engine calls `lookup()` to see how this exact
pattern has performed historically, and the improvement loop reads these
aggregates to decide what to change.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import MemoryEntry, MemoryLog


def make_key(signal_type: str, market_structure: str, direction: str) -> str:
    return f"{signal_type}|{market_structure}|{direction}"


def lookup(
    db: Session, signal_type: str, market_structure: str, direction: str
) -> Optional[Dict[str, float]]:
    k = make_key(signal_type, market_structure, direction)
    e = db.query(MemoryEntry).filter_by(key=k).first()
    if e is None:
        return None
    return {
        "key": e.key,
        "signal_type": e.signal_type,
        "market_structure": e.market_structure,
        "direction": e.direction,
        "total": e.total,
        "wins": e.wins,
        "losses": e.losses,
        "tp_hits": e.tp_hits,
        "sl_hits": e.sl_hits,
        "avg_r": e.avg_r,
        "expectancy": e.expectancy,
        "win_rate": (e.wins / e.total) if e.total else 0.0,
    }


def record_outcome(
    db: Session,
    signal_type: str,
    market_structure: str,
    direction: str,
    outcome: str,  # tp / sl / be / manual
    r_multiple: float = 0.0,
    signal_id: Optional[int] = None,
    notes: str = "",
) -> Dict[str, float]:
    """Record one resolved signal and keep the aggregate up to date."""
    k = make_key(signal_type, market_structure, direction)
    e = db.query(MemoryEntry).filter_by(key=k).first()
    if e is None:
        e = MemoryEntry(
            key=k,
            signal_type=signal_type,
            market_structure=market_structure,
            direction=direction,
            total=0,
            wins=0,
            losses=0,
            tp_hits=0,
            sl_hits=0,
            avg_r=0.0,
            expectancy=0.0,
        )
        db.add(e)

    e.total += 1
    if outcome == "tp":
        e.wins += 1
        e.tp_hits += 1
    elif outcome == "sl":
        e.losses += 1
        e.sl_hits += 1
    # breakeven / manual are neutral for win/loss but still count.
    e.avg_r = (e.avg_r * (e.total - 1) + r_multiple) / e.total
    e.expectancy = e.avg_r  # average R per trade = expectancy
    db.add(e)

    log = MemoryLog(
        signal_id=signal_id,
        signal_type=signal_type,
        market_structure=market_structure,
        direction=direction,
        outcome=outcome,
        r_multiple=r_multiple,
        notes=notes,
    )
    db.add(log)
    db.commit()
    db.refresh(e)
    return lookup(db, signal_type, market_structure, direction) or {}


def recent_logs(db: Session, limit: int = 50) -> List[MemoryLog]:
    return (
        db.query(MemoryLog)
        .order_by(MemoryLog.created_at.desc())
        .limit(limit)
        .all()
    )


def summarize(db: Session) -> Dict[str, float]:
    agg = db.query(
        func.sum(MemoryEntry.total),
        func.sum(MemoryEntry.wins),
        func.sum(MemoryEntry.losses),
        func.sum(MemoryEntry.tp_hits),
        func.sum(MemoryEntry.sl_hits),
    ).first()
    total = agg[0] or 0
    wins = agg[1] or 0
    losses = agg[2] or 0
    return {
        "total": total,
        "wins": wins,
        "losses": losses,
        "tp_hits": agg[3] or 0,
        "sl_hits": agg[4] or 0,
        "win_rate": (wins / total) if total else 0.0,
    }


def failing_types(db: Session, min_total: int = 8) -> List[Dict[str, float]]:
    """Return signal types whose historical win-rate is poor (for the
    improvement engine to investigate)."""
    rows = db.query(MemoryEntry).all()
    out = []
    for e in rows:
        if e.total >= min_total:
            wr = e.wins / e.total
            if wr < 0.45:
                out.append(
                    {
                        "key": e.key,
                        "signal_type": e.signal_type,
                        "market_structure": e.market_structure,
                        "direction": e.direction,
                        "total": e.total,
                        "win_rate": wr,
                        "avg_r": e.avg_r,
                        "expectancy": e.expectancy,
                    }
                )
    return sorted(out, key=lambda x: x["win_rate"])
