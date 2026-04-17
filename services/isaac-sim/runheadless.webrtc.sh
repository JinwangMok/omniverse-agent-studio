#!/usr/bin/env bash
# Launch Isaac Sim in headless WebRTC streaming mode.
# Reads ISAACSIM_HOST, ISAACSIM_SIGNAL_PORT, ISAACSIM_STREAM_PORT, DEFAULT_STAGE from env.
set -euo pipefail

HOST="${ISAACSIM_HOST:-127.0.0.1}"
SIGNAL_PORT="${ISAACSIM_SIGNAL_PORT:-49100}"
STREAM_PORT="${ISAACSIM_STREAM_PORT:-47998}"
DEFAULT_STAGE="${DEFAULT_STAGE:-/workspace/stages/default.usda}"

exec ./runheadless.sh -v \
  --/exts/omni.kit.livestream.app/primaryStream/publicIp="${HOST}" \
  --/exts/omni.kit.livestream.app/primaryStream/signalPort="${SIGNAL_PORT}" \
  --/exts/omni.kit.livestream.app/primaryStream/streamPort="${STREAM_PORT}" \
  --/app/defaultScene="${DEFAULT_STAGE}" \
  "$@"
