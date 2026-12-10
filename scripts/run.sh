#!/usr/bin/env sh
# Launch the workbench on macOS or Linux: ./scripts/run.sh [--reset-demo] [--live] [--port 8000]
# --live uses the Gemini investigator when GEMINI_API_KEY is set (in the shell or in .env); otherwise the recorded replay runs.
set -e
cd "$(dirname "$0")/.."
if [ -f .env ]; then set -a; . ./.env; set +a; fi
if [ ! -x .venv/bin/python ]; then
  echo "Creating .venv and installing the service..."
  python3 -m venv .venv
  .venv/bin/python -m pip install --quiet --upgrade pip
  .venv/bin/python -m pip install --quiet -e '.[dev]'
fi
if [ ! -f web/dist/index.html ]; then
  echo "Building the workbench UI..."
  (cd web && npm ci --no-audit --no-fund && npm run build)
fi
echo "Open the address printed below (default http://127.0.0.1:8000)"
exec .venv/bin/python -m missingapi.serve --host 127.0.0.1 "$@"
