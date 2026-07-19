"""Pydantic v2 schemas for request/response validation."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class _ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ----------------------------- Auth -----------------------------
class UserCreate(BaseModel):
    email: str = Field(min_length=3)
    name: str
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    email: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserOut(_ORM):
    id: int
    email: str
    name: str
    is_admin: bool
    created_at: datetime


# ----------------------------- Symbol -----------------------------
class SymbolCreate(BaseModel):
    symbol: str
    name: str
    base: str
    quote: str
    is_active: bool = True


class SymbolOut(_ORM):
    id: int
    symbol: str
    name: str
    base: str
    quote: str
    is_active: bool
    created_at: datetime


# ----------------------------- Strategy -----------------------------
class StrategyCreate(BaseModel):
    name: str
    description: str = ""
    is_active: bool = True
    enabled_modules: list[str] = ["M1", "M2", "M3", "M4", "M6", "M7"]
    params: dict[str, Any] = Field(default_factory=dict)


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None
    enabled_modules: Optional[list[str]] = None
    params: Optional[dict[str, Any]] = None


class StrategyOut(_ORM):
    id: int
    name: str
    description: str
    is_active: bool
    enabled_modules: str
    params: str
    user_id: int
    created_at: datetime
    updated_at: datetime


# ----------------------------- Signal -----------------------------
class SignalCreate(BaseModel):
    symbol: str
    direction: str
    signal_type: str
    market_structure: str = "RANGE"
    timeframe: str = "15m"
    price: float
    entry: float
    stop: float
    target: float
    confluence_score: float = 0.0
    rrr: float = 0.0
    status: str = "pending"
    strategy_id: Optional[int] = None
    mtf: dict[str, Any] = Field(default_factory=dict)
    notes: str = ""


class SignalUpdate(BaseModel):
    direction: Optional[str] = None
    signal_type: Optional[str] = None
    market_structure: Optional[str] = None
    price: Optional[float] = None
    entry: Optional[float] = None
    stop: Optional[float] = None
    target: Optional[float] = None
    confluence_score: Optional[float] = None
    rrr: Optional[float] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class SignalOut(_ORM):
    id: int
    symbol: str
    direction: str
    signal_type: str
    market_structure: str
    timeframe: str
    price: float
    entry: float
    stop: float
    target: float
    confluence_score: float
    rrr: float
    status: str
    strategy_id: Optional[int]
    mtf: str
    notes: str
    created_at: datetime
    updated_at: datetime


# ----------------------------- Trade -----------------------------
class TradeCreate(BaseModel):
    signal_id: Optional[int] = None
    symbol: str
    direction: str
    entry: float
    stop: float
    target: float
    size: float = 0.0
    risk_pct: float = 0.0
    status: str = "open"
    outcome: Optional[str] = None
    exit_price: Optional[float] = None
    pnl: float = 0.0
    pnl_pct: float = 0.0
    r_multiple: float = 0.0
    notes: str = ""


class TradeUpdate(BaseModel):
    entry: Optional[float] = None
    stop: Optional[float] = None
    target: Optional[float] = None
    size: Optional[float] = None
    risk_pct: Optional[float] = None
    status: Optional[str] = None
    outcome: Optional[str] = None
    exit_price: Optional[float] = None
    pnl: Optional[float] = None
    pnl_pct: Optional[float] = None
    r_multiple: Optional[float] = None
    notes: Optional[str] = None


class TradeOut(_ORM):
    id: int
    signal_id: Optional[int]
    symbol: str
    direction: str
    entry: float
    stop: float
    target: float
    size: float
    risk_pct: float
    status: str
    outcome: Optional[str]
    exit_price: Optional[float]
    pnl: float
    pnl_pct: float
    r_multiple: float
    opened_at: datetime
    closed_at: Optional[datetime]
    notes: str


# ----------------------------- Backtest -----------------------------
class BacktestCreate(BaseModel):
    name: str
    strategy_id: Optional[int] = None
    symbol: str
    timeframe: str = "15m"
    start: str = ""
    end: str = ""
    note: str = ""


class BacktestOut(_ORM):
    id: int
    name: str
    strategy_id: Optional[int]
    symbol: str
    timeframe: str
    start: str
    end: str
    trades: int
    win_rate: float
    avg_r: float
    expectancy: float
    max_drawdown: float
    profit_factor: float
    sharpe: float
    params: str
    note: str
    created_at: datetime


# ----------------------------- Memory -----------------------------
class MemoryEntryOut(_ORM):
    id: int
    key: str
    signal_type: str
    market_structure: str
    direction: str
    total: int
    wins: int
    losses: int
    tp_hits: int
    sl_hits: int
    avg_r: float
    expectancy: float
    last_updated: datetime


class MemoryLogOut(_ORM):
    id: int
    signal_id: Optional[int]
    signal_type: str
    market_structure: str
    direction: str
    outcome: str
    r_multiple: float
    notes: str
    created_at: datetime


# ----------------------------- Improvement / Score -----------------------------
class ImprovementLogOut(_ORM):
    id: int
    module_id: str
    module_name: str
    action: str
    before_score: float
    after_score: float
    change_summary: str
    reason: str
    created_at: datetime


class ScoreCardOut(_ORM):
    id: int
    module_id: str
    module_name: str
    score: float
    metrics: str
    tested_at: datetime
    iteration: int


# ----------------------------- Levels -----------------------------
class LevelCreate(BaseModel):
    symbol: str
    kind: str
    price_low: float
    price_high: float
    strength: float = 0.0
    touches: int = 1
    timeframe: str = "1h"
    notes: str = ""


class LevelUpdate(BaseModel):
    price_low: Optional[float] = None
    price_high: Optional[float] = None
    strength: Optional[float] = None
    touches: Optional[int] = None
    notes: Optional[str] = None


class LevelOut(_ORM):
    id: int
    symbol: str
    kind: str
    price_low: float
    price_high: float
    strength: float
    touches: int
    timeframe: str
    notes: str
    created_at: datetime


# ----------------------------- Engine -----------------------------
class EngineStateOut(_ORM):
    id: int
    running: bool
    auto_improve: bool
    interval_seconds: int
    iteration: int
    last_run: Optional[datetime]
    last_note: str
    updated_at: datetime


class EngineStateUpdate(BaseModel):
    running: Optional[bool] = None
    auto_improve: Optional[bool] = None
    interval_seconds: Optional[int] = None


class Message(BaseModel):
    detail: str
    data: Optional[Any] = None


class AnalyzeRequest(BaseModel):
    symbol: str = "BTCUSDT"
    strategy_id: Optional[int] = None
    regime: Optional[str] = None


# Re-map forward refs
Token.model_rebuild()
