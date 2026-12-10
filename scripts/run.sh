#!/usr/bin/env sh
# Launch the workbench on macOS or Linux: ./scripts/run.sh [--reset-demo] [--port 8000]
set -e
cd "$(dirname "$0")/.."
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
echo "Open http://127.0.0.1:8000"
exec .venv/bin/python -m missingapi.serve --host 127.0.0.1 --port 8000 "$@"
