#!/bin/bash
set -euo pipefail
# Use the caller’s activated environment and preserve prior reports.
cd "$(dirname "$0")/../../.."
mkdir -p .artifacts/reports
# 设置环境
export TOKENIZERS_PARALLELISM=false

# 运行全量评估并记录日志
echo "Starting full evaluation at $(date)"
nohup python -m riskagent_agenticrag.evaluation.run \
  --label unified_pipeline_final_v1 \
  --enable-ragas \
  --profile all \
  --retrieval-k 1,3,5,10 \
  --include-latency \
  > .artifacts/full_eval_$(date +%Y%m%d_%H%M%S).log 2>&1 &

PID=$!
echo "Evaluation running in background (PID: $PID)"
echo "Monitor with: tail -f .artifacts/full_eval_*.log"
echo "Check status with: ps aux | grep $PID"
