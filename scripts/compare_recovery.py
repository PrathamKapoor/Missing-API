"""Run paired refund investigations on a local server with live Gemini enabled."""
import argparse
import json
from pathlib import Path

import httpx

from refund_drill import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--live", action="store_true", required=True,
                        help="allow a live model trial on the local server")
    args = parser.parse_args()
    results = {}
    with args.output.open("x", encoding="utf-8") as output:
        with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=95, trust_env=False) as client:
            for lane in ("simulated", "live"):
                try:
                    results[lane] = run(client, lane)
                except (httpx.HTTPError, TimeoutError, KeyError, ValueError, TypeError) as error:
                    results[lane] = {"passed": False, "error": type(error).__name__}
        json.dump(results, output, indent=2)
    for lane, trial in results.items():
        print(lane, "passed" if trial["passed"] else "failed", trial.get("error", ""))
        for phase in trial.get("phases", []):
            print(phase["mode"], phase["fault"], phase["verdict"], phase["run"]["status"], phase["seconds"])
    return int(not all(trial["passed"] for trial in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
