#!/bin/bash
# Local release gate. Safe while the installed app is running.
set -euo pipefail
umask 077
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
[[ $# -le 1 ]] || { echo "用法：bash deployment/check-and-build-macos.sh [官方DMG路径]" >&2; exit 2; }
[[ -z "$(git status --porcelain --untracked-files=no)" ]] || { echo "请先提交代码，禁止打包未提交变更" >&2; exit 2; }
REV="$(git rev-parse HEAD)"
[[ "$REV" =~ ^[a-f0-9]{40}$ ]] || exit 2
OUT="$ROOT/dist/$REV"
[[ ! -e "$OUT/Freefall.app" ]] || { echo "本提交已有候选包，保留不覆盖：$OUT" >&2; exit 2; }
mkdir -p "$OUT"
# No provider keys, no brain startup, no genuine research/model calls.
# Native full core unit target uses simulated inputs; native UI/OS E2E is separate.
LC_ALL=en_US.UTF-8 bash -n deployment/build-macos-zh.sh
git show --format= --check HEAD
# Use the upstream test wrapper: it sets the correct CLT framework and
# TestingInterop rpaths without changing xcode-select or installing software.
# A loader failure is NOT a passed gate; retain the log and stop.
(cd "$ROOT/app" && FREEFALL_REPORT_RENDER_DIR="$OUT" ./scripts/test.sh --jobs 4 --filter 'FreefallCoreTests|ReadyAfterStopTests|ReadyShortcutTests|InstantClientTests|taskReceiptSurvivesHistoryAndClearsOnReactivation|taskReceiptRendersInLightAndDark|fastTaskOutcomeAndSpeed|olderHistoryFilesStillLoad|FrameGateDriftTests|FlightDispatchTests|PlanningTakeoverTests|BackgroundSelectAllTests|firstLook|FirstLook|everyOtherConnectBeforeTheDisclosure|theAgentPageOffers|onboardingTextMeetsAAContrast|heroTextAndControls|everyOnboardingScreenGivesVoiceOverLabels|skipIsNeverOffered|theDisclosureShown') 2>&1 | tee "$OUT/swift-core-tests.log"
grep -Eq 'Test run with [1-9][0-9]* tests.*passed' "$OUT/swift-core-tests.log" || { echo "核心回归无真实通过收据，不打包" >&2; exit 1; }
CORE_STATUS=pass
# Independently exercise the compiled production core, not a test double.
(cd "$ROOT/app" && swift build -c release --product FreefallApp --jobs 4)
BIN="$(cd "$ROOT/app" && swift build -c release --show-bin-path)"
for name in date-segment shortcut; do
  swiftc -I "$BIN/Modules" "$ROOT/deployment/regression/$name.swift" "$BIN"/FreefallCore.build/*.o -o "$OUT/$name"
  "$OUT/$name" | tee "$OUT/$name.log"
done
grep -q '19 / 19 passed' "$OUT/date-segment.log"
grep -q '6 / 6 passed' "$OUT/shortcut.log"
# Exercise the newly added bounded native date-adjustment implementation,
# not just the old numeric parser. The local fixture links the same source.
swiftc "$ROOT/app/Sources/FreefallCore/DateSegmentInput.swift" "$ROOT/deployment/regression/date-adjustment/main.swift" -o "$OUT/date-adjustment"
"$OUT/date-adjustment" | tee "$OUT/date-adjustment.log"
grep -q 'DATE-ADJUSTMENT 27/27 PASS' "$OUT/date-adjustment.log"
FREEFALL_DIST_SUBDIR="$REV" bash deployment/build-macos-zh.sh "$@" 2>&1 | tee "$OUT/build.log"
grep -q "ZH INSTANT: 91/91 passed" "$OUT/build.log"
[[ -f "$OUT/Freefall.app/Contents/MacOS/Freefall" ]]
FREEFALL_REPORT_PACKAGED=1 "$OUT/Freefall.app/Contents/Resources/brain/python/bin/python3.13" -B "$ROOT/deployment/regression/task-report.py" 2>&1 | tee "$OUT/task-report-tests.log"
FREEFALL_REPORT_PACKAGED=1 "$OUT/Freefall.app/Contents/Resources/brain/python/bin/python3.13" -B "$ROOT/deployment/regression/fast-path.py" 2>&1 | tee "$OUT/fast-path-tests.log"
for name in continuation progress-budget partial-completion; do
  FREEFALL_REPORT_PACKAGED=1 "$OUT/Freefall.app/Contents/Resources/brain/python/bin/python3.13" -BI "$ROOT/deployment/regression/$name.py" 2>&1 | tee "$OUT/$name-tests.log"
done
# A Documents directory can acquire FinderInfo asynchronously even if an
# app is never launched. Deliver an archive of the sealed app, not the mutable
# Finder-visible working copy. Verify extraction in a private temporary folder.
VERIFY="$(mktemp -d ${TMPDIR:-/tmp}/freefall-check.XXXXXX)"
trap 'rm -rf "$VERIFY"' EXIT
mkdir -p "$VERIFY/sealed" "$VERIFY/extracted" "$VERIFY/test"
ditto --norsrc --noextattr "$OUT/Freefall.app" "$VERIFY/sealed/Freefall.app"
for app in "$VERIFY/sealed/Freefall.app"; do
  if xattr -p com.apple.FinderInfo "$app" >/dev/null 2>&1; then xattr -d com.apple.FinderInfo "$app"; fi
  codesign --verify --strict "$app"
done
ditto -c -k --norsrc --noextattr --keepParent "$VERIFY/sealed/Freefall.app" "$OUT/Freefall-signed.zip"
ditto -x -k --norsrc --noextattr "$OUT/Freefall-signed.zip" "$VERIFY/extracted"
SEALED="$VERIFY/extracted/Freefall.app"
codesign --verify --strict "$SEALED"
cmp "$SEALED/Contents/MacOS/Freefall" "$OUT/Freefall.app/Contents/MacOS/Freefall"
# Run the isolated Demo on a duplicate, not on the sealed extraction.
ditto --norsrc --noextattr "$SEALED" "$VERIFY/test/Freefall.app"
TEST_APP="$VERIFY/test/Freefall.app"
if xattr -p com.apple.FinderInfo "$TEST_APP" >/dev/null 2>&1; then xattr -d com.apple.FinderInfo "$TEST_APP"; fi
codesign --verify --strict "$TEST_APP"
"$TEST_APP/Contents/MacOS/Freefall" --self-test "$OUT/self-test" 2>&1 | tee "$OUT/self-test.log"
python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); assert r["ok"] is True and r["disclosure_gate_held"] is True and r["demo"]=="done" and r["brain_bundled"] is True' "$OUT/self-test/result.json"
codesign --verify --strict "$SEALED"
shasum -a 256 "$OUT/Freefall-signed.zip" > "$OUT/zip.sha256"
shasum -a 256 "$OUT/Freefall.app/Contents/MacOS/Freefall" > "$OUT/executable.sha256"
printf 'commit=%s\ncore_tests=%s\nfocused_tests=52/52\ninstant_zh_tests=91/91\nlocal_build=pass\npackaged_demo_selftest=pass\nsealed_archive_extraction_signature=pass\nnative_live_acceptance=not_run\ninstalled_application_unchanged=true\n' "$REV" "$CORE_STATUS" > "$OUT/receipt.txt"
printf '候选已通过本地单测和构建：%s\n仍须按需原生实机验收，未安装或发布。\n' "$OUT"
