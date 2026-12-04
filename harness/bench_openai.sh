#!/bin/zsh
# One drawing per row, four OpenAI models in sequence (subscription only). Resumable: rerun to continue.
cd "$(dirname "$0")/.."
for m in gpt-6.2-sol gpt-6.2-astra gpt-6.1-sol gpt-6-luna; do
  echo "=== $m $(date)"
  caffeinate -i python3 ~/.claude/scripts/heavy-job.py --wait --max-wait 21600 -- python3 harness/bench_run.py --provider openai --model $m --workers 2 --out-name bench_v1
  code=$?
  echo "=== $m exit $code $(date)"
  [ $code -eq 3 ] && break
done
