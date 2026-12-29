#!/bin/bash
# Verified source deployment only; no live app launch, no privilege changes.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
[[ $# -le 1 ]] || { echo "Usage: bash install.sh [official v0.3.0 DMG]"; exit 2; }
exec /bin/bash "$ROOT/deployment/build-macos-zh.sh" "$@"
