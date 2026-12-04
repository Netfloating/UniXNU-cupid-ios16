#!/usr/bin/env bash
# Replay the resolved XNU patch order locally, without a compiler.
# Mirrors unixnu's order: arch -> soc -> os -> device.
# usage: tools/replay-patches.sh XNU_SOURCE_DIR
set -euo pipefail
XNU=${1:?usage: replay-patches.sh XNU_SOURCE_DIR}
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
UNIXNU=${UNIXNU_CHECKOUT:-$ROOT/build/unixnu-ios}
ARCH=$UNIXNU/profiles/arch/arm64e
PROFILE=$UNIXNU/profiles/os/ios-27.0.1-24A446
SOC=$ROOT/port/UniXNU-sm8450-common
DEVICE=$ROOT/port/UniXNU-cupid

apply_series() {
  local series=$1 base=$2 label=$3
  [ -f "$series" ] || { echo "missing series: $series" >&2; return 1; }
  local line file
  while IFS= read -r line; do
    case "$line" in ''|'#'*) continue;; esac
    case "$line" in
      arch:*)   file="$ARCH/${line#arch:}";;
      soc:*)    file="$SOC/${line#soc:}";;
      os:*)     file="$PROFILE/${line#os:}";;
      device:*) file="$DEVICE/${line#device:}";;
      *)        file="$base/$line";;
    esac
    if [ ! -f "$file" ]; then echo "MISSING [$label] $file"; return 1; fi
    if ! git -C "$XNU" apply --check "$file" 2>/tmp/replay.err; then
      echo "FAIL [$label] $(basename "$file")"; sed -n '1,4p' /tmp/replay.err; return 1
    fi
    git -C "$XNU" apply "$file"
    echo "ok   [$label] $(basename "$file")"
  done < "$series"
}

echo "== arch";   apply_series "$ARCH/patches/xnu/series" "$ARCH/patches/xnu" arch
echo "== soc";    apply_series "$SOC/patches/xnu-12377/series" "$SOC/patches/xnu-12377" soc
echo "== os";     apply_series "$PROFILE/patches/xnu/series" "$PROFILE/patches/xnu" os
echo "== device"; apply_series "$DEVICE/patches/xnu/series" "$DEVICE/patches/xnu" device
echo "all series applied"
