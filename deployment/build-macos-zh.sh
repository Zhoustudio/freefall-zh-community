#!/bin/bash
# Build a Chinese candidate from the pinned, checksum-verified upstream runtime.
# Never installs or starts Freefall; never downloads account data or trusts a new CA.
set -euo pipefail
umask 077
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUTPUT="$ROOT/dist"
if [[ -n "${FREEFALL_DIST_SUBDIR:-}" ]]; then
  [[ "$FREEFALL_DIST_SUBDIR" =~ ^[a-f0-9]{40}$ ]] || { echo "Invalid build ID" >&2; exit 1; }
  OUTPUT="$OUTPUT/$FREEFALL_DIST_SUBDIR"
fi
DEST="$OUTPUT/Freefall.app"
DMG_SHA=bc37dc6cbb36a2012c6d833a562198d22c6b5311a3845b37b33a27eaf754af58
URL=https://github.com/walidboulanouar/freefall/releases/download/v0.3.2/Freefall-macOS.dmg
fail() { printf '错误：%s\n' "$*" >&2; exit 1; }
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || fail "仅支持 Apple 芯片 Mac"
[[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 14 ]] || fail "需要 macOS 14 或以上"
command -v swift >/dev/null || fail "请先安装 Xcode 命令行工具"
[[ $# -le 1 ]] || fail "用法：bash deployment/build-macos-zh.sh [官方DMG路径]"
[[ ! -e "$DEST" ]] || fail "dist/Freefall.app 已存在，请先移至其他位置，避免覆盖候选"
if [[ -e "$ROOT/.git" ]]; then
  [[ -z "$(git -C "$ROOT" status --porcelain --untracked-files=no)" ]] || fail "请先提交或撤销未提交源码"
else
  printf '源码归档模式：请确认从本社区仓库固定版本标签下载。\n'
fi
WORK="$(mktemp -d)"
MOUNT="$WORK/mount"
MOUNTED=0
RESTORE=0
OLD_KCS=()
cleanup() {
  if [[ "$MOUNTED" = 1 ]]; then hdiutil detach "$MOUNT" >/dev/null || true; fi
  if [[ "$RESTORE" = 1 ]]; then security list-keychains -d user -s "${OLD_KCS[@]}" >/dev/null || printf '警告：请核对钥匙串搜索列表\n' >&2; fi
  rm -rf "$WORK"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
DMG="${1:-$WORK/Freefall-macOS.dmg}"
if [[ $# = 0 ]]; then
  curl --fail --location --proto '=https' --tlsv1.2 --retry 2 --output "$DMG" "$URL"
fi
[[ -f "$DMG" ]] || fail "找不到官方 DMG"
[[ "$(shasum -a 256 "$DMG" | awk '{print $1}')" == "$DMG_SHA" ]] || fail "官方 DMG SHA-256 不匹配，拒绝构建"
printf '官方安装包哈希通过。\n'
mkdir "$MOUNT"
hdiutil attach -readonly -nobrowse -mountpoint "$MOUNT" "$DMG" >/dev/null
MOUNTED=1
[[ -d "$MOUNT/Freefall.app" ]] || fail "官方应用结构不符"
STAGE="$WORK/Freefall.app"
ditto --norsrc --noextattr "$MOUNT/Freefall.app" "$STAGE"
hdiutil detach "$MOUNT" >/dev/null
MOUNTED=0
(cd "$ROOT/app" && swift build -c release --product FreefallApp --jobs 4)
BIN="$(cd "$ROOT/app" && swift build -c release --show-bin-path)"
cp -X "$BIN/FreefallApp" "$STAGE/Contents/MacOS/Freefall"
mkdir -p "$STAGE/Contents/Resources/zh-Hans.lproj"
cp -X "$ROOT"/app/Resources/zh-Hans.lproj/*.strings "$STAGE/Contents/Resources/zh-Hans.lproj/"
if /usr/libexec/PlistBuddy -c 'Print :CFBundleLocalizations' "$STAGE/Contents/Info.plist" >/dev/null 2>&1; then
  /usr/libexec/PlistBuddy -c 'Delete :CFBundleLocalizations' "$STAGE/Contents/Info.plist"
fi
/usr/libexec/PlistBuddy -c 'Add :CFBundleLocalizations array' "$STAGE/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleLocalizations:0 string zh-Hans' "$STAGE/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :CFBundleLocalizations:1 string en' "$STAGE/Contents/Info.plist"
plutil -lint "$STAGE/Contents/Info.plist" >/dev/null
PYTHON="$STAGE/Contents/Resources/brain/python/bin/python3.13"
PKG="$STAGE/Contents/Resources/brain/python/lib/python3.13/site-packages/freefall"
# Overlay the complete reviewed package from this checkout, rather than an
# incomplete hard-coded list of modules from the previous upstream release.
# All source code is from a committed tree, never personal application data.
find "$PKG" -type d -name __pycache__ -prune -exec rm -rf {} +
(cd "$ROOT/src/freefall" && find . -type f -name '*.py' -print0) | while IFS= read -r -d '' rel; do
  mkdir -p "$PKG/$(dirname "$rel")"
  cp -X "$ROOT/src/freefall/$rel" "$PKG/$rel"
  "$PYTHON" -BI -c 'import py_compile,sys; py_compile.compile(sys.argv[1],doraise=True,invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)' "$PKG/$rel"
done
/usr/libexec/PlistBuddy -c 'Set :CFBundleShortVersionString 0.3.2' "$STAGE/Contents/Info.plist"
"$PYTHON" -BI - "$ROOT/src/freefall" "$PKG" <<'PY_VERIFY'
from pathlib import Path
import hashlib, sys
def digests(root):
    root = Path(root)
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*.py") if p.is_file()}
assert digests(sys.argv[1]) == digests(sys.argv[2]), "packaged Python source differs from reviewed tree"
print("Packaged Python source hashes verified.")
PY_VERIFY
"$PYTHON" -BI -c 'from freefall.brain.prompt import ELEMENT_PROMPT; from freefall.server.dispatch import safe_refusal_category as f; assert "AXIncrementor" in ELEMENT_PROMPT and f("ax_date_unverified",None)=="ax_date_unverified"'
# Validate the actual packaged Python parser (no provider/HTTP calls).
"$PYTHON" -BI "$ROOT/deployment/regression/instant_zh.py"
cp -X "$ROOT/src/freefall/update_keys.json" "$PKG/update_keys.json"
cp -X "$ROOT/LICENSE" "$STAGE/Contents/Resources/LICENSE"
cp -X "$ROOT/NOTICE.md" "$STAGE/Contents/Resources/NOTICE.md"
cp -X "$ROOT/THIRD_PARTY_NOTICES.md" "$STAGE/Contents/Resources/THIRD_PARTY_NOTICES.md"
# Per-device local certificate, using upstream's dedicated-keychain implementation.
# The private key and password remain on this device. Restore the search list.
case "${FREEFALL_SIGNING_MODE:-adhoc}" in
adhoc)
  # No certificate/keychain changes. The recipient must follow normal macOS trust checks.
  codesign --force --sign - --options runtime --timestamp=none --entitlements "$ROOT/app/Resources/Freefall.entitlements" "$STAGE"
  codesign --verify --strict "$STAGE"
  ;;
local)
while IFS= read -r kc; do
  [[ -z "$kc" ]] || OLD_KCS+=("$kc")
done < <(security list-keychains -d user | sed -e 's/^[[:space:]]*"//' -e 's/"[[:space:]]*$//')
[[ ${#OLD_KCS[@]} -gt 0 ]] || fail "无法核对现有钥匙串列表"
RESTORE=1
KC="$HOME/Library/Keychains/freefall-signing.keychain-db"
ID="$(/bin/sh "$ROOT/app/scripts/local-identity.sh")"
[[ "$ID" =~ ^[A-Fa-f0-9]{40}$ ]] || fail "签名身份格式异常"
NEW_KCS=("${OLD_KCS[@]}")
if [[ ! " ${OLD_KCS[*]} " == *" $KC "* ]]; then NEW_KCS+=("$KC"); fi
security list-keychains -d user -s "${NEW_KCS[@]}"
codesign --keychain "$KC" --force --options runtime --timestamp=none --entitlements "$ROOT/app/Resources/Freefall.entitlements" --sign "$ID" "$STAGE"
codesign --verify --strict "$STAGE"
codesign -d -r- "$STAGE" 2>&1 | grep -i "$ID" >/dev/null
security list-keychains -d user -s "${OLD_KCS[@]}"
RESTORE=0
  ;;
*) fail "未知签名模式（adhoc 或 local）";;
esac
mkdir -p "$OUTPUT"
mv "$STAGE" "$DEST"
printf '构建验证通过：%s\n当前安装未被更改。\n' "$DEST"
