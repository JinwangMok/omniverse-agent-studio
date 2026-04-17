#!/usr/bin/env bash
# Healthcheck: verify Isaac Sim WebRTC signaling port is accepting connections.
set -euo pipefail

HOST="${ISAACSIM_HOST:-127.0.0.1}"
PORT="${ISAACSIM_SIGNAL_PORT:-49100}"

exec bash -c "echo > /dev/tcp/${HOST}/${PORT}" 2>/dev/null
