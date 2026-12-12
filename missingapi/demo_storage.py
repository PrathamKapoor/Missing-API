"""Private, short-lived snapshots for the synthetic Vercel workbench."""
import base64
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import zlib

import httpx
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

MAX_BYTES = 8 * 1024 * 1024


def snapshot(home):
    files = [home / "missingapi.sqlite3", *(home / "artifacts").glob("*.json")]
    data = {p.name: base64.b64encode(p.read_bytes()).decode("ascii") for p in files}
    raw = json.dumps(data, sort_keys=True).encode()
    if len(raw) > MAX_BYTES:
        raise HTTPException(507, "Demo workspace full. Reset the demo to continue.")
    return zlib.compress(raw, 1)


def restore(home, content):
    decoder = zlib.decompressobj()
    raw = decoder.decompress(content, MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or not decoder.eof:
        raise ValueError("Invalid snapshot")
    files = json.loads(raw)
    (home / "missingapi.sqlite3").write_bytes(base64.b64decode(files.pop("missingapi.sqlite3"), validate=True))
    (home / "artifacts").mkdir()
    for name, value in files.items():
        if not re.fullmatch(r"[a-f0-9]{64}\.json", name):
            raise ValueError("Invalid artifact name")
        (home / "artifacts" / name).write_bytes(base64.b64decode(value, validate=True))


class PrivateBlob:
    """Vercel Blob v13 private reads and conditional PUT using the existing HTTP client."""

    def __init__(self, token):
        parts = token.split("_")
        if len(parts) < 5 or not re.fullmatch("[a-zA-Z0-9]+", parts[3]):
            raise ValueError("Invalid store configuration")
        self.origin = f"https://{parts[3].lower()}.private.blob.vercel-storage.com"
        self.headers = {"Authorization": f"Bearer {token}"}

    @staticmethod
    def path(sid):
        return "workbench/v1/" + hashlib.sha256(sid.encode()).hexdigest()

    async def load(self, client, sid):
        response = await client.get(f"{self.origin}/{self.path(sid)}?cache=0", headers=self.headers)
        if response.status_code == 404:
            return None, None
        response.raise_for_status()
        return response.content, response.headers["etag"]

    async def save(self, client, sid, data, etag, original):
        headers = {**self.headers, "x-api-version": "13", "x-vercel-blob-access": "private",
                   "x-add-random-suffix": "0", "x-allow-overwrite": "0", "x-ttl-days": "1",
                   "x-content-type": "application/octet-stream"}
        if etag:
            headers.update({"x-if-match": etag, "x-allow-overwrite": "1"})
        async def put():
            return await client.put("https://vercel.com/api/blob/", params={"pathname": self.path(sid)},
                                    headers=headers, content=data)

        response = await put()
        if etag and response.status_code == 412:
            # CDN ETags can differ from the write API's canonical version. Read metadata
            # FIRST, then recheck the exact snapshot. The second PUT is still conditional.
            meta = await client.get("https://vercel.com/api/blob", params={"url": self.path(sid)},
                                    headers={**self.headers, "x-api-version": "13"})
            meta.raise_for_status()
            version = meta.json()["etag"]
            if version and version != etag and (await self.load(client, sid))[0] == original:
                headers["x-if-match"] = version
                response = await put()
        if response.status_code in (409, 412) or b"precondition_failed" in response.content.lower():
            raise HTTPException(409, "This workspace changed. Refresh before continuing.")
        response.raise_for_status()


async def dispatch(token, cookie, factory, scope, receive):
    # Never return success or set a new cookie until the corresponding state is committed.
    async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
        storage = PrivateBlob(token)
        data, etag = await storage.load(client, cookie) if cookie else (None, None)
        sid = cookie if data is not None else uuid4().hex
        with TemporaryDirectory() as directory:
            home = Path(directory)
            if data is not None:
                await run_in_threadpool(restore, home, data)
            child = await run_in_threadpool(factory, home)
            events = []

            async def buffer(event):
                events.append(event)

            await child(scope, receive, buffer)
            if events[0]["status"] < 500 and (data is None or scope["method"] not in {"GET", "HEAD"}):
                updated = await run_in_threadpool(snapshot, home)
                if updated != data:
                    await storage.save(client, sid, updated, etag, data)
            return sid, events
