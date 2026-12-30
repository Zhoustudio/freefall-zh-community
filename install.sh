#!/bin/sh
# Fixed-source community candidate build. Never install or change credentials.
set -eu
ROOT="$(cd "$(dirname "$0")" && pwd)"
[ "$#" -eq 0 ] || { echo '用法: bash install.sh（在固定社区源码目录）' >&2; exit 2; }
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || { echo '需要 Apple Silicon macOS' >&2; exit 2; }
unset FREEFALL_SIGN_ID FREEFALL_NOTARY_PROFILE FREEFALL_NOTARY_KEY FREEFALL_NOTARY_KEY_ID FREEFALL_NOTARY_ISSUER
FREEFALL_SIGNING=adhoc FREEFALL_LOCAL_SIGN=0 exec /bin/sh "$ROOT/scripts/build_dmg.sh" --check
