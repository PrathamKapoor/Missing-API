"""Vercel entry point for the synthetic, per-browser recorded demo."""
from collections import OrderedDict
from dataclasses import dataclass
from functools import partial
from pathlib import Path
import os
import re
from shutil import rmtree
from threading import Lock
from uuid import uuid4
import zlib

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Receive, Scope, Send


from missingapi.demo_storage import dispatch
from missingapi.agent.providers import select_route
from missingapi.api import create_app
from missingapi.api.routes import DEMO, authenticate, public_routes


SESSION_ROOT = Path("/tmp/missingapi-demo")
MAX_SESSIONS = 64
SESSION_ID = re.compile(r"[a-f0-9]{32}")


def session_app(home):
    child = create_app(home=home, inline_worker=True, offline_only=True)
    with child.state.store.transaction() as conn:
        empty = not child.state.store.list(conn)
    if empty:
        child.state.reset_demo("demo")
    return child


@dataclass
class BrowserSession:
    app: FastAPI | None = None
    active: int = 0


class DemoSessions:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.lock = Lock()
        self.root = None
        self.sessions = OrderedDict()

    def acquire(self, cookie):
        with self.lock:
            root = SESSION_ROOT.resolve()
            if self.root != root:
                # Recover stores if the process restarted while its temporary disk survived.
                paths = (path for path in root.glob("*") if SESSION_ID.fullmatch(path.name)
                         and path.resolve() == path and path.is_dir())
                self.sessions = OrderedDict((path.name, BrowserSession())
                                            for path in sorted(paths, key=lambda path: path.stat().st_mtime))
                self.root = root

            session_id = cookie if cookie in self.sessions else None
            while len(self.sessions) + (session_id is None) > MAX_SESSIONS:
                oldest = next((key for key, session in self.sessions.items()
                               if key != session_id and not session.active), None)
                if oldest is None:
                    raise HTTPException(503, "Demo sessions are busy. Try again shortly.")
                path = root / oldest
                if path.resolve() != path:
                    raise HTTPException(503, "Demo session storage is unavailable.")
                if path.exists():
                    rmtree(path)
                del self.sessions[oldest]

            if session_id is None:
                session_id = uuid4().hex
                self.sessions[session_id] = BrowserSession()
            session = self.sessions[session_id]
            if session.app is None:
                session.app = session_app(root / session_id)
            session.active += 1
            self.sessions.move_to_end(session_id)
            return session_id, session

    def release(self, session):
        with self.lock:
            session.active -= 1

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        session_id = None

        async def wrap(event):
            if event["type"] == "http.response.start":
                headers = MutableHeaders(scope=event)
                headers["cache-control"] = "private, no-store"
                if session_id is not None:
                    headers.append("set-cookie", f"mapi_demo={session_id}; Path=/; Secure; HttpOnly; SameSite=Lax")
            await send(event)

        route = request.query_params.get("_route", request.url.path.removeprefix("/api/"))
        if not re.fullmatch(r"[A-Za-z0-9_./-]{1,256}", route) or ".." in route:
            response = JSONResponse({"detail": "Invalid API route"}, status_code=404)
            return await response(scope, receive, wrap)
        path = "/api/" + route
        routed = dict(scope, path=path, raw_path=path.encode(), root_path="")
        if path in PUBLIC_PATHS:
            return await self.app(routed, receive, wrap)

        try:
            if route in {"audits", "demo/reset", "fixtures"} or route.startswith("audits/"):
                authenticate(request.headers.get("x-principal"), request.headers.get("x-role"))
            cookie = request.cookies.get("mapi_demo", "")
            token = os.getenv("BLOB_READ_WRITE_TOKEN")
            if token:
                session_id, events = await dispatch(token, cookie if SESSION_ID.fullmatch(cookie) else None,
                                                    session_app, routed, receive)
                for event in events:
                    await wrap(event)
                return
            if os.getenv("VERCEL_ENV") == "production":
                raise HTTPException(503, "Shared demo storage is not configured.")
            session_id, session = await run_in_threadpool(self.acquire, cookie)
        except HTTPException as exc:
            response = JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
            return await response(scope, receive, wrap)
        except (OSError, httpx.HTTPError, ValueError, KeyError, zlib.error):
            response = JSONResponse({"detail": "Demo session storage is unavailable."}, status_code=503)
            return await response(scope, receive, wrap)

        try:
            await session.app(routed, receive, wrap)
        finally:
            await run_in_threadpool(self.release, session)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
public = public_routes(partial(select_route, DEMO), offline_only=True)
PUBLIC_PATHS = frozenset(route.path for route in public.routes)
app.include_router(public)
app.add_middleware(DemoSessions)
