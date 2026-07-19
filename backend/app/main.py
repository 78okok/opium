"""FastAPI application entrypoint.

Wires the database, auth, all routers, CORS, optional static frontend serving,
the demo seed, and starts the background quality loop.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .db import SessionLocal, init_db
from .engine.loop import LoopRunner
from .routers import api, auth, market
from .seed import seed

loop_runner = LoopRunner()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()
    loop_runner.start()
    yield
    loop_runner.stop()


app = FastAPI(title="Opium — Crypto Trading Agent", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(market.router)
app.include_router(api.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "opium-trading-agent"}


# Serve the built frontend if present (React/Vite `frontend/dist`).
_FRONTEND_DIST = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
if os.path.isdir(_FRONTEND_DIST):
    app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="frontend")
