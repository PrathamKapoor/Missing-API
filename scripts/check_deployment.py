"""Read-only check for a static-only deploy, swallowed API routes and lost query parameters."""
import argparse
import re
import sys

import httpx


def check(client):
    failures = []
    for path in ("/", "/judge", "/workbench"):
        try:
            page = client.get(path)
            page.raise_for_status()
            if 'id="root"' not in page.text or "text/html" not in page.headers.get("content-type", ""):
                raise ValueError("expected the app shell")
            script = re.search(r'src="(/assets/[^"]+\.js)"', page.text)
            if not script:
                raise ValueError("no production script")
            asset = client.get(script[1])
            asset.raise_for_status()
            if "javascript" not in asset.headers.get("content-type", ""):
                raise ValueError("script returned the wrong content type")
        except (ValueError, httpx.HTTPError) as error:
            failures.append(f"{path}: {error}")
    checks = {
        "/api/health": ("ok", True),
        "/api/judge/check?lookup=none": ("verdict", "INFORMATION_GAP"),
        "/api/judge/check?lookup=current": ("verdict", "SUFFICIENT"),
        "/api/judge/check?lookup=stale": ("verdict", "INFORMATION_GAP"),
        "/api/judge/refund?evidence=hidden": ("verdict", "INFORMATION_GAP"),
        "/api/judge/refund?evidence=current": ("verdict", "SUFFICIENT"),
        "/api/judge/refund?evidence=timeout": ("verdict", "UNKNOWN"),
    }
    for path, (key, expected) in checks.items():
        try:
            reply = client.get(path)
            reply.raise_for_status()
            data = reply.json()
            if not isinstance(data, dict) or data.get(key) != expected:
                raise ValueError(f"expected {key}={expected}")
        except (ValueError, httpx.HTTPError) as error:
            failures.append(f"{path}: {error}")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", nargs="?", default="http://127.0.0.1:8000")
    with httpx.Client(base_url=parser.parse_args().origin, timeout=20) as client:
        errors = check(client)
    print(*errors, sep="\n")
    print(f"{10 - len(errors)}/10 route checks passed")
    sys.exit(int(bool(errors)))
