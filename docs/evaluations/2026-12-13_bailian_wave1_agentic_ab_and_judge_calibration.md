# 第 4 次 A/B (`fixed_workflow` vs `run_agentic_rag`, N=20) 与 30 题 DeepSeek Judge 一致性校准报告

- **评测时间**：2026-12-13 14:06:40 UTC
- **模型**：`deepseek-v4-pro`
- **隔离声明**：在 `risk-rag` Pod 内使用 `/tmp/eval_milvus` 只读副本执行，未触碰线上 `/app/.milvus` 索引锁。

## 1. 第 4 次 A/B 对比（20 题分层抽样，seed=42）

| 分支 | Gate Pass Rate | Recall@5 | Answer Relevancy | Citation Cov | 平均 Tokens/题 | 延迟 p50 / p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `fixed_workflow` (LangGraph) | 0.6000 | 0.7000 | 0.8768 | 1.0000 | 3286.8 | 23824.21 / 49685.79 |
| `agentic_rag` (raw ok=1.0000, avg_tools=3.4) | 0.3500 | 0.7000 | 0.9596 | 1.0000 | 12122.4 | 35456.1 / 44978.82 |

### 配对 Bootstrap 95% 置信区间 (`agentic_rag - fixed_workflow`, N=20)

- **Gate Pass Rate delta**: `-0.2500` (`[-0.5000, +0.0500]`, p=0.104)
- **Recall@5 delta**: `+0.0000` (`[-0.2000, +0.2000]`, p=1.0)
- **Answer Relevancy delta**: `+0.0828` (`[+0.0100, +0.1536]`, p=0.023)
- **Tokens/query delta**: `+8835.6` (`[+6059.1, +11667.5]`, p=0.0)
- **Latency (ms) delta**: `+398.3` (`[-6556.7, +7141.0]`, p=0.921)

## 2. LLM Judge vs Deterministic Gate/Gold Verdict Agreement (NOT Human Blind Annotation, N=30)

- **重要口径声明**：本节测量的是独立 DeepSeek Judge (`temperature=0`, 盲测 `status`) 与 Phase-5 确定性 Evidence/Numeric Gate 判决之间的吻合度（15 `ok` + 15 `failed`, `seed=42`），**并非人工双盲标注 κ**；已同步导出人工盲审底稿 `2026-12-06_judge_calibration_30q_worksheet.json` 供人工复核。
- **Raw Agreement**: `0.5000` (15/30)
- **Expected Chance Agreement**: `0.5000`
- **Cohen kappa**: `0.0000`
- **Confusion Matrix (Ref=Gate `ok`=1 / `failed`=0)**: `TP=13`, `FP=13`, `TN=2`, `FN=2`
