"""Application configuration & global constants."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "opium.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Auth
SECRET_KEY = os.getenv("OPIUM_SECRET_KEY", "opium-dev-secret-change-me-in-prod-0123456789")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 12  # 12h

# Session / candle sizing
TIMEFRAMES = ["1h", "4h", "15m", "5m"]
TF_MINUTES = {"5m": 5, "15m": 15, "1h": 60, "4h": 240}

# Default engine parameters (Module presets). All live in the DB too, these are
# the documented defaults the agent starts from.
DEFAULT_PARAMS = {
    # Module 1 — market structure
    "structure_pivot_bars": 2,          # N bars before/after for fractal swing
    "structure_min_swings": 3,          # swings needed to confirm a trend
    # Module 2 — Opening Range Breakout
    "orb_window_minutes": 15,           # primary window
    "orb_window_alt_minutes": 30,       # alt preset
    "orb_rvol_min": 1.5,                # volume confirmation
    "orb_rsi_long_min": 55,
    "orb_rsi_long_max": 70,
    "orb_rsi_short_min": 30,
    "orb_rsi_short_max": 45,
    "orb_ema_period": 20,
    "orb_stop_atr_mult": 0.7,           # stop = 0.7–1.0 ATR inside/below range
    "orb_stop_atr_mult_max": 1.0,
    "orb_target_r_multiple": 1.8,       # measured move target R:R
    "orb_narrow_atr_quantile": 0.33,    # narrow range = bottom third of ATR rel
    # Module 3 — VWAP
    "vwap_band_sigmas": [1, 2],
    "vwap_reclaim_volume_mult": 1.3,
    # Module 4 — S/R + inside bar
    "sr_lookback": 200,
    "sr_min_touches": 2,
    "inside_bar_min_bars": 1,
    "session_confidence": {             # session confidence multiplier
        "asia": 0.85,
        "london": 1.1,
        "newyork": 1.15,
        "london_close": 0.9,
        "off": 0.8,
    },
    # Module 6 — volume / RVOL
    "rvol_lookback": 20,
    "rvol_min_gate": 1.2,               # non-negotiable gate across modules
    # Module 7 — risk
    "risk_max_daily_trades": 5,
    "risk_min_confluence": 6.0,         # min confluence score to fire
    "risk_per_trade_pct": 1.0,          # 1% account risk (range 1-2)
    "risk_rr_floor": 2.0,               # require >= 2:1 reward:risk
    "risk_min_atr_gate": 0.0,           # min volatility gate (dynamic)
    # Multi-timeframe
    "mtf_timeframes": ["1h", "4h", "15m", "5m"],
    "mtf_min_aligned": 2,               # min TFs agreeing on bias
    # Scoring / improvement loop
    "loop_interval_seconds": 60,
    "score_target": 9.0,
    "improve_max_param_trials": 6,
}

# The 7 documented modules — used by the scorer & improvement loop.
MODULES = [
    {"id": "M1", "name": "Market Structure Detection", "doc": "structure state machine"},
    {"id": "M2", "name": "Opening Range Breakout", "doc": "primary intraday engine"},
    {"id": "M3", "name": "VWAP Bias & Bands", "doc": "trend/bias gate"},
    {"id": "M4", "name": "Support/Resistance + Inside Bar", "doc": "range-day trading"},
    {"id": "M5", "name": "Order Blocks / Institutional Footprint", "doc": "advanced layer"},
    {"id": "M6", "name": "Universal Volume / Algo Confirmation", "doc": "shared gate"},
    {"id": "M7", "name": "Risk Management & Selectivity", "doc": "execution constraints"},
]
