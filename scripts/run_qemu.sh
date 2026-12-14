#!/usr/bin/env sh
set -eu
if [ -z "${SENTINELX_QEMU_COMMAND:-}" ]; then
  echo "Set SENTINELX_QEMU_COMMAND to the QEMU invocation for your licensed QNX image/BSP." >&2
  exit 2
fi
echo "Launching the explicitly configured QNX target command."
exec sh -c "$SENTINELX_QEMU_COMMAND"
