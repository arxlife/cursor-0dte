from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.dashboard.state import DashboardState

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(state: DashboardState) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        state.bind_loop(asyncio.get_running_loop())
        yield

    app = FastAPI(title="0DTE SPY Dashboard", version="1.0.0", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/state")
    async def get_state() -> dict:
        return state.full_state()

    @app.get("/api/health")
    async def health() -> dict:
        return {"ok": True, "engine_status": state.engine_status}

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        await websocket.accept()
        queue = state.subscribe()
        try:
            await websocket.send_json({"type": "init", "payload": state.full_state()})
            while True:
                message = await queue.get()
                await websocket.send_json(message)
        except WebSocketDisconnect:
            pass
        finally:
            state.unsubscribe(queue)

    return app
