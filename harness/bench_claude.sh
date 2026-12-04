#!/bin/zsh
# One drawing per row, four Claude models in sequence (subscription only). Needs both weekly windows < 85%; resumable.
cd "$(dirname "$0")/.."
for m in claude-sonnet-5-5 claude-opus-5-5 claude-fable-5-2 claude-haiku-5-5; do
  echo "=== $m $(date)"
  caffeinate -i python3 ~/.claude/scripts/heavy-job.py --wait --max-wait 21600 -- python3 harness/bench_run.py --provider anthropic --model $m --workers 2 --quota-cap 85 --out-name bench_v1
  code=$?
  echo "=== $m exit $code $(date)"
  [ $code -eq 3 ] && break
done
