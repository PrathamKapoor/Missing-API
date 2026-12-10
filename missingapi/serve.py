"""Run the local audit service and optionally serve the built workbench."""
import argparse

import uvicorn

from .api import create_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    parser.add_argument("--reset-demo", action="store_true")
    parser.add_argument("--live", action="store_true", help="Enable Gemini model discovery and live routing.")
    parser.add_argument("--record-live", action="store_true", help="Record live model calls for offline replay.")
    args = parser.parse_args()
    app = create_app(live_enabled=args.live or args.record_live, record_live=args.record_live)
    if args.reset_demo:
        app.state.reset_demo("local-service-owner")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
