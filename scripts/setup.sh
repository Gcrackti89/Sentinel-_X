#!/usr/bin/env sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
cd "$ROOT"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3.11 or newer is required (set PYTHON to its executable)." >&2
  exit 1
fi

"$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else "Python 3.11 or newer is required")'
"$PYTHON" -m venv .venv
".venv/bin/python" -m pip install -r requirements.txt
printf '%s\n' "Host environment is ready. Activate .venv and set SENTINELX_TRANSPORT=mock."
