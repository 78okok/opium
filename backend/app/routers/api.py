"""Main API router: resource CRUD + signal engine + research/loop endpoints."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import security
from ..config import DEFAULT_PARAMS
from ..db import get_db
from ..engine import improvement, scorer
from ..engine.loop import get_state, load_params, run_tick
from ..engine.market_data import build_mtf
from ..engine.memory import lookup, recent_logs, summarize
from ..engine.signal import generate_signals
from ..models import (
    Backtest,
    EngineState,
    ImprovementLog,
    Level,
    MemoryEntry,
    MemoryLog,
    ScoreCard,
    Signal,
    Strategy,
    Symbol,
    Trade,
    User,
)
from ..schemas import (
    AnalyzeRequest,
    BacktestCreate,
    BacktestOut,
    EngineStateOut,
    EngineStateUpdate,
    ImprovementLogOut,
    LevelCreate,
    LevelOut,
    LevelUpdate,
    MemoryEntryOut,
    MemoryLogOut,
    Message,
    ScoreCardOut,
    SignalCreate,
    SignalOut,
    SignalUpdate,
    StrategyCreate,
    StrategyOut,
    StrategyUpdate,
    SymbolCreate,
    SymbolOut,
    TradeCreate,
    TradeOut,
    TradeUpdate,
)
from ..engine.backtest import run_backtest

router = APIRouter(prefix="/api", tags=["api"])
_current = security.get_current_user


# ----------------------------- helpers -----------------------------
def _params(db: Session, strategy_id: Optional[int]) -> Dict[str, Any]:
    base = load_params(db)
    if strategy_id:
        st = db.get(Strategy, strategy_id)
        if st and st.params and st.params not in ("{}", "", "null"):
            try:
                base = {**base, **json.loads(st.params)}
            except Exception:
                pass
    return base


def _enabled(db: Session, strategy_id: Optional[int]) -> List[str]:
    if strategy_id:
        st = db.get(Strategy, strategy_id)
        if st and st.enabled_modules:
            return [m for m in st.enabled_modules.split(",") if m.strip()]
    return ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]


def _analyze(symbol: str, db: Session, strategy_id: Optional[int], regime: Optional[str]):
    params = _params(db, strategy_id)
    enabled = _enabled(db, strategy_id)
    mtf = build_mtf(symbol, regime, count_5m=2400)
    mtf_candles = {tf: mtf[tf][-200:] for tf in ["1h", "4h", "15m", "5m"] if len(mtf[tf]) >= 200}
    mem_fn = lambda st, ms, d: lookup(db, st, ms, d)
    return generate_signals(
        symbol, mtf_candles, params, enabled, mem_fn, {"equity": 10000, "daily_trades": 0}
    )


# ----------------------------- Symbols -----------------------------
@router.get("/symbols", response_model=List[SymbolOut])
def list_symbols(db: Session = Depends(get_db), user: User = Depends(_current)) -> List[Symbol]:
    return db.query(Symbol).order_by(Symbol.symbol).all()


@router.post("/symbols", response_model=SymbolOut)
def create_symbol(b: SymbolCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Symbol:
    if db.query(Symbol).filter_by(symbol=b.symbol).first():
        raise HTTPException(400, "Symbol exists")
    s = Symbol(**b.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.put("/symbols/{sid}", response_model=SymbolOut)
def update_symbol(sid: int, b: SymbolCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Symbol:
    s = db.get(Symbol, sid)
    if not s:
        raise HTTPException(404, "Not found")
    for k, v in b.model_dump().items():
        setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return s


@router.delete("/symbols/{sid}")
def delete_symbol(sid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Message:
    s = db.get(Symbol, sid)
    if not s:
        raise HTTPException(404, "Not found")
    db.delete(s)
    db.commit()
    return Message(detail="deleted")


# ----------------------------- Strategies -----------------------------
@router.get("/strategies", response_model=List[StrategyOut])
def list_strategies(db: Session = Depends(get_db), user: User = Depends(_current)) -> List[Strategy]:
    return db.query(Strategy).filter_by(user_id=user.id).order_by(Strategy.id.desc()).all()


@router.post("/strategies", response_model=StrategyOut)
def create_strategy(b: StrategyCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Strategy:
    s = Strategy(
        name=b.name, description=b.description, is_active=b.is_active,
        enabled_modules=",".join(b.enabled_modules),
        params=json.dumps(b.params), user_id=user.id,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.put("/strategies/{sid}", response_model=StrategyOut)
def update_strategy(sid: int, b: StrategyUpdate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Strategy:
    s = db.get(Strategy, sid)
    if not s:
        raise HTTPException(404, "Not found")
    if b.name is not None:
        s.name = b.name
    if b.description is not None:
        s.description = b.description
    if b.is_active is not None:
        s.is_active = b.is_active
    if b.enabled_modules is not None:
        s.enabled_modules = ",".join(b.enabled_modules)
    if b.params is not None:
        s.params = json.dumps(b.params)
    db.commit()
    db.refresh(s)
    return s


@router.delete("/strategies/{sid}")
def delete_strategy(sid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Message:
    s = db.get(Strategy, sid)
    if not s:
        raise HTTPException(404, "Not found")
    db.delete(s)
    db.commit()
    return Message(detail="deleted")


# ----------------------------- Signals -----------------------------
@router.get("/signals", response_model=List[SignalOut])
def list_signals(
    db: Session = Depends(get_db), user: User = Depends(_current),
    limit: int = Query(100, le=500), status: Optional[str] = None,
) -> List[Signal]:
    q = db.query(Signal)
    if status:
        q = q.filter_by(status=status)
    return q.order_by(Signal.created_at.desc()).limit(limit).all()


@router.post("/signals/analyze", dependencies=[Depends(_current)])
def analyze(req: AnalyzeRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    return _analyze(req.symbol, db, req.strategy_id, req.regime)


@router.post("/signals/generate", response_model=SignalOut, dependencies=[Depends(_current)])
def generate(req: AnalyzeRequest, db: Session = Depends(get_db)) -> Signal:
    result = _analyze(req.symbol, db, req.strategy_id, req.regime)
    sig = result.get("signal")
    if not sig:
        raise HTTPException(404, "No actionable signal from current market structure")
    srow = Signal(
        symbol=req.symbol, direction=sig["direction"], signal_type=sig["type"],
        market_structure=sig.get("structure_state", "RANGE"), timeframe=sig.get("tf", "5m"),
        price=sig["entry"], entry=sig["entry"], stop=sig["stop"], target=sig["target"],
        confluence_score=sig.get("confluence_score", 0.0),
        rrr=sig.get("risk", {}).get("rrr", 0.0), status="pending",
        strategy_id=req.strategy_id,
        mtf=json.dumps({
            "candidates": len(result.get("candidates", [])),
            "alignment": sig.get("alignment_tfs", []),
            "memory": sig.get("memory"),
        }),
        notes="generated by engine",
    )
    db.add(srow)
    db.commit()
    db.refresh(srow)
    return srow


@router.post("/signals", response_model=SignalOut)
def create_signal(b: SignalCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Signal:
    s = Signal(**b.model_dump())
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@router.get("/signals/{sid}", response_model=SignalOut)
def get_signal(sid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Signal:
    s = db.get(Signal, sid)
    if not s:
        raise HTTPException(404, "Not found")
    return s


@router.put("/signals/{sid}", response_model=SignalOut)
def update_signal(sid: int, b: SignalUpdate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Signal:
    s = db.get(Signal, sid)
    if not s:
        raise HTTPException(404, "Not found")
    for k, v in b.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(s, k, v)
    db.commit()
    db.refresh(s)
    return s


@router.delete("/signals/{sid}")
def delete_signal(sid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Message:
    s = db.get(Signal, sid)
    if not s:
        raise HTTPException(404, "Not found")
    db.delete(s)
    db.commit()
    return Message(detail="deleted")


# ----------------------------- Trades -----------------------------
@router.get("/trades", response_model=List[TradeOut])
def list_trades(db: Session = Depends(get_db), user: User = Depends(_current), limit: int = Query(200, le=1000)) -> List[Trade]:
    return db.query(Trade).order_by(Trade.opened_at.desc()).limit(limit).all()


@router.post("/trades", response_model=TradeOut)
def create_trade(b: TradeCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Trade:
    t = Trade(**b.model_dump())
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@router.put("/trades/{tid}", response_model=TradeOut)
def update_trade(tid: int, b: TradeUpdate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Trade:
    t = db.get(Trade, tid)
    if not t:
        raise HTTPException(404, "Not found")
    for k, v in b.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(t, k, v)
    db.commit()
    db.refresh(t)
    return t


@router.delete("/trades/{tid}")
def delete_trade(tid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Message:
    t = db.get(Trade, tid)
    if not t:
        raise HTTPException(404, "Not found")
    db.delete(t)
    db.commit()
    return Message(detail="deleted")


# ----------------------------- Levels (S/R + Order Blocks) -----------------------------
@router.get("/levels", response_model=List[LevelOut])
def list_levels(db: Session = Depends(get_db), user: User = Depends(_current), kind: Optional[str] = None) -> List[Level]:
    q = db.query(Level)
    if kind:
        q = q.filter_by(kind=kind)
    return q.order_by(Level.created_at.desc()).all()


@router.post("/levels", response_model=LevelOut)
def create_level(b: LevelCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Level:
    l = Level(**b.model_dump())
    db.add(l)
    db.commit()
    db.refresh(l)
    return l


@router.put("/levels/{lid}", response_model=LevelOut)
def update_level(lid: int, b: LevelUpdate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Level:
    l = db.get(Level, lid)
    if not l:
        raise HTTPException(404, "Not found")
    for k, v in b.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(l, k, v)
    db.commit()
    db.refresh(l)
    return l


@router.delete("/levels/{lid}")
def delete_level(lid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Message:
    l = db.get(Level, lid)
    if not l:
        raise HTTPException(404, "Not found")
    db.delete(l)
    db.commit()
    return Message(detail="deleted")


# ----------------------------- Backtests -----------------------------
@router.get("/backtests", response_model=List[BacktestOut])
def list_backtests(db: Session = Depends(get_db), user: User = Depends(_current)) -> List[Backtest]:
    return db.query(Backtest).order_by(Backtest.created_at.desc()).all()


@router.post("/backtests", response_model=BacktestOut)
def create_backtest(b: BacktestCreate, db: Session = Depends(get_db), user: User = Depends(_current)) -> Backtest:
    params = _params(db, b.strategy_id)
    enabled = _enabled(db, b.strategy_id)
    bt = run_backtest(
        db, b.symbol, b.timeframe, params, enabled,
        update_memory=False, name=b.name, note=b.note,
    )
    return bt


@router.get("/backtests/{bid}", response_model=BacktestOut)
def get_backtest(bid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Backtest:
    bt = db.get(Backtest, bid)
    if not bt:
        raise HTTPException(404, "Not found")
    return bt


@router.delete("/backtests/{bid}")
def delete_backtest(bid: int, db: Session = Depends(get_db), user: User = Depends(_current)) -> Message:
    bt = db.get(Backtest, bid)
    if not bt:
        raise HTTPException(404, "Not found")
    db.delete(bt)
    db.commit()
    return Message(detail="deleted")


# ----------------------------- Memory -----------------------------
@router.get("/memory", response_model=List[MemoryEntryOut])
def list_memory(db: Session = Depends(get_db), user: User = Depends(_current)) -> List[MemoryEntry]:
    return db.query(MemoryEntry).order_by(MemoryEntry.total.desc()).all()


@router.get("/memory/summary")
def memory_summary(db: Session = Depends(get_db), user: User = Depends(_current)) -> Dict[str, Any]:
    return summarize(db)


@router.get("/memory/logs", response_model=List[MemoryLogOut])
def memory_logs(db: Session = Depends(get_db), user: User = Depends(_current), limit: int = Query(100, le=500)) -> List[MemoryLog]:
    return recent_logs(db, limit)


# ----------------------------- Improvement / Scores / Engine -----------------------------
@router.get("/scores", response_model=List[ScoreCardOut])
def list_scores(db: Session = Depends(get_db), user: User = Depends(_current)) -> List[ScoreCard]:
    return db.query(ScoreCard).order_by(ScoreCard.module_id).all()


@router.post("/scores/run", response_model=List[ScoreCardOut])
def run_scores(db: Session = Depends(get_db), user: User = Depends(_current)) -> List[ScoreCard]:
    params = load_params(db)
    scorer.score_all(params, db)
    return db.query(ScoreCard).order_by(ScoreCard.module_id).all()


@router.get("/improvement/logs", response_model=List[ImprovementLogOut])
def improvement_logs(db: Session = Depends(get_db), user: User = Depends(_current), limit: int = Query(200, le=1000)) -> List[ImprovementLog]:
    return db.query(ImprovementLog).order_by(ImprovementLog.created_at.desc()).limit(limit).all()


@router.post("/improvement/run", dependencies=[Depends(_current)])
def run_improvement(db: Session = Depends(get_db)) -> Dict[str, Any]:
    params = load_params(db)
    return improvement.improve(params, db)


@router.get("/engine", response_model=EngineStateOut)
def engine_state(db: Session = Depends(get_db), user: User = Depends(_current)) -> EngineState:
    return get_state(db)


@router.post("/engine", response_model=EngineStateOut)
def update_engine(b: EngineStateUpdate, db: Session = Depends(get_db), user: User = Depends(_current)) -> EngineState:
    s = get_state(db)
    if b.running is not None:
        s.running = b.running
    if b.auto_improve is not None:
        s.auto_improve = b.auto_improve
    if b.interval_seconds is not None:
        s.interval_seconds = max(5, b.interval_seconds)
    db.commit()
    db.refresh(s)
    return s


@router.post("/engine/tick", dependencies=[Depends(_current)])
def engine_tick(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return run_tick(db)


# ----------------------------- Dashboard -----------------------------
@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: User = Depends(_current)) -> Dict[str, Any]:
    counts = {
        "signals": db.query(func.count(Signal.id)).scalar(),
        "trades": db.query(func.count(Trade.id)).scalar(),
        "strategies": db.query(func.count(Strategy.id)).scalar(),
        "backtests": db.query(func.count(Backtest.id)).scalar(),
        "levels": db.query(func.count(Level.id)).scalar(),
        "memory_entries": db.query(func.count(MemoryEntry.id)).scalar(),
        "memory_logs": db.query(func.count(MemoryLog.id)).scalar(),
    }
    scores = db.query(ScoreCard).order_by(ScoreCard.module_id).all()
    state = get_state(db)
    mem = summarize(db)
    open_trades = db.query(func.count(Trade.id)).filter(Trade.status == "open").scalar()
    recent_signals = db.query(Signal).order_by(Signal.created_at.desc()).limit(8).all()
    recent_trades = db.query(Trade).order_by(Trade.opened_at.desc()).limit(8).all()
    return {
        "counts": counts,
        "scores": [
            {"module_id": s.module_id, "module_name": s.module_name, "score": s.score}
            for s in scores
        ],
        "engine": {
            "running": state.running,
            "auto_improve": state.auto_improve,
            "iteration": state.iteration,
            "last_run": state.last_run,
            "last_note": state.last_note,
            "interval_seconds": state.interval_seconds,
        },
        "memory": mem,
        "open_trades": open_trades,
        "recent_signals": [SignalOut.model_validate(x).model_dump() for x in recent_signals],
        "recent_trades": [TradeOut.model_validate(x).model_dump() for x in recent_trades],
    }
