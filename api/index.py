"""Vercel entry point for the synthetic, per-browser recorded demo."""
from functools import lru_cache
from pathlib import Path
import re
from uuid import uuid4

from fastapi import FastAPI, Request
from starlette.types import ASGIApp, Receive, Scope, Send
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders

from missingapi.api import create_app


SESSION_ROOT = Path("/tmp/missingapi-demo")


@lru_cache(maxsize=64)
def session_app(session):
    # Ephemeral by design. Each function instance has its own temporary disk.
    child = create_app(home=SESSION_ROOT / session, inline_worker=True, offline_only=True)
    with child.state.store.transaction() as conn:
        empty = not child.state.store.list(conn)
    if empty:
        child.state.reset_demo("demo")
    return child


class DemoSessions:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        route = request.query_params.get("_route", request.url.path.removeprefix("/api/"))
        if not re.fullmatch(r"[A-Za-z0-9_./-]{1,256}", route) or ".." in route:
            response = JSONResponse({"detail": "Invalid API route"}, status_code=404)
            return await response(scope, receive, send)
        session = request.cookies.get("mapi_demo", "")
        if not re.fullmatch("[a-f0-9]{32}", session):
            session = uuid4().hex
        child = session_app(session)
        path = "/api/" + route

        async def wrap(event):
            if event["type"] == "http.response.start":
                headers = MutableHeaders(scope=event)
                headers["cache-control"] = "private, no-store"
                headers.append("set-cookie", f"mapi_demo={session}; Path=/; Secure; HttpOnly; SameSite=Lax")
            await send(event)

        await child(dict(scope, path=path, raw_path=path.encode(), root_path=""), receive, wrap)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(DemoSessions)
