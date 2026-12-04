#!/usr/bin/env bash
# Requeue a GitHub Actions run only when it was cancelled before any step ran
# (hosted macOS arm64 capacity). Stop on success or on a real step failure.
set -u
run=${1:?run id}
export PATH="$HOME/.local/bin:$PATH"
repo=obaosp/UniXNU-cupid
for i in $(seq 1 36); do
  line=$(gh run view "$run" --repo "$repo" --json status,conclusion --jq '.status + " " + .conclusion' 2>/dev/null || echo "unknown unknown")
  echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) attempt-check $i: $line"
  case "$line" in
    "completed success") echo "SUCCESS $run"; exit 0 ;;
    "completed failure")
      steps=$(gh run view "$run" --repo "$repo" --json jobs --jq '[.jobs[].steps[]?] | length' 2>/dev/null || echo 0)
      echo "  failure with $steps executed steps"
      if [ "$steps" = "0" ]; then
        echo "  zero-step capacity cancellation; requeue"
        gh run rerun "$run" --repo "$repo" >/dev/null 2>&1 || true
      else
        echo "CODE FAILURE $run"; exit 1
      fi
      ;;
  esac
  sleep 600
done
echo "TIMEOUT $run"; exit 2
