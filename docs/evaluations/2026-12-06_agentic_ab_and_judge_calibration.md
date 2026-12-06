# 第 4 次 A/B (`fixed_workflow` vs `run_agentic_rag`, N=20) 与 30 题 DeepSeek Judge 一致性校准报告

- **评测时间**：2026-12-06 10:24:13 UTC
- **模型**：`deepseek-ai/DeepSeek-V3`
- **隔离声明**：在 `risk-rag` Pod 内使用 `/tmp/eval_milvus` 只读副本执行，未触碰线上 `/app/.milvus` 索引锁。

## 1. 第 4 次 A/B 对比（20 题分层抽样，seed=42）

| 分支 | Gate Pass Rate | Recall@5 | Answer Relevancy | Citation Cov | 平均 Tokens/题 | 延迟 p50 / p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `fixed_workflow` (LangGraph) | 0.6000 | 0.9000 | 0.9027 | 1.0000 | 2045.8 | 21196.6 / 30327.81 |
| `agentic_rag` (raw ok=1.0000, avg_tools=2.35) | 0.0000 | 0.2500 | 0.9571 | 1.0000 | 5664.1 | 14814.51 / 27673.32 |

### 配对 Bootstrap 95% 置信区间 (`agentic_rag - fixed_workflow`, N=20)

- **Gate Pass Rate delta**: `-0.6000` (`[-0.8000, -0.4000]`, p=0.0)
- **Recall@5 delta**: `-0.6500` (`[-0.8500, -0.4500]`, p=0.0)
- **Answer Relevancy delta**: `+0.0544` (`[+0.0035, +0.1150]`, p=0.03)
- **Tokens/query delta**: `+3618.3` (`[+2416.7, +4808.6]`, p=0.0)
- **Latency (ms) delta**: `-6828.3` (`[-12128.2, -2124.4]`, p=0.003)

## 2. LLM Judge vs Deterministic Gate/Gold Verdict Agreement (NOT Human Blind Annotation, N=30)

- **重要口径声明**：本节测量的是独立 DeepSeek Judge (`temperature=0`, 盲测 `status`) 与 Phase-5 确定性 Evidence/Numeric Gate 判决之间的吻合度（15 `ok` + 15 `failed`, `seed=42`），**并非人工双盲标注 κ**；已同步导出人工盲审底稿 `2026-12-06_judge_calibration_30q_worksheet.json` 供人工复核。
- **Raw Agreement**: `0.5333` (16/30)
- **Expected Chance Agreement**: `0.5000`
- **Cohen kappa**: `0.0667`
- **Confusion Matrix (Ref=Gate `ok`=1 / `failed`=0)**: `TP=12`, `FP=11`, `TN=4`, `FN=3`
