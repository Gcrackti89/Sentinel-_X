#!/usr/bin/env sh
set -eu
if ! command -v q++ >/dev/null 2>&1; then
  echo "QNX q++ was not found. Enter a configured QNX SDP 8.0 environment." >&2
  exit 1
fi
make -C qnx qnx "${@}"
