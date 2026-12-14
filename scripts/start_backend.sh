#!/usr/bin/env sh
set -eu
export SENTINELX_TRANSPORT="${SENTINELX_TRANSPORT:-mock}"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
