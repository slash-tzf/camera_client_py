#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_PATH="$PROJECT_ROOT/.venv/bin/activate"

if [[ ! -f "$VENV_PATH" ]]; then
  echo "Virtual environment not found at $VENV_PATH" >&2
  echo "Create it with: python3 -m venv .venv" >&2
  exit 1
fi

# shellcheck source=/dev/null
source "$VENV_PATH"

# Default values
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-12349}"
FPS="${FPS:-60.0}"
WIDTH="${WIDTH:-640}"
HEIGHT="${HEIGHT:-360}"

echo "Starting mock server..."
echo "Host: $HOST"
echo "Port: $PORT"
echo "FPS: $FPS"
echo "Resolution: ${WIDTH}x${HEIGHT}"
echo ""

exec python "$SCRIPT_DIR/mock_server.py" \
  --host "$HOST" \
  --port "$PORT" \
  --fps "$FPS" \
  --width "$WIDTH" \
  --height "$HEIGHT" \
  "$@"
