# 第 4 次 A/B (`fixed_workflow` vs `run_agentic_rag`, N=20) 与 30 题 DeepSeek Judge 一致性校准报告

- **评测时间**：2026-12-07 07:03:59 UTC
- **模型**：`deepseek-ai/DeepSeek-V4-Pro`
- **隔离声明**：在 `risk-rag` Pod 内使用 `/tmp/eval_milvus` 只读副本执行，未触碰线上 `/app/.milvus` 索引锁。

## 1. 第 4 次 A/B 对比（20 题分层抽样，seed=42）

| 分支 | Gate Pass Rate | Recall@5 | Answer Relevancy | Citation Cov | 平均 Tokens/题 | 延迟 p50 / p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `fixed_workflow` (LangGraph) | 0.8500 | 0.9000 | 0.7745 | 1.0000 | 6318.8 | 104408.85 / 291024.89 |
| `agentic_rag` (raw ok=1.0000, avg_tools=4.4) | 0.0500 | 0.0500 | 0.7168 | 1.0000 | 14890.6 | 26705.19 / 38733.13 |

### 配对 Bootstrap 95% 置信区间 (`agentic_rag - fixed_workflow`, N=20)

- **Gate Pass Rate delta**: `-0.8000` (`[-1.0000, -0.5500]`, p=0.0)
- **Recall@5 delta**: `-0.8500` (`[-1.0000, -0.7000]`, p=0.0)
- **Answer Relevancy delta**: `-0.0577` (`[-0.2600, +0.1555]`, p=0.583)
- **Tokens/query delta**: `+8571.8` (`[+6028.6, +11080.2]`, p=0.0)
- **Latency (ms) delta**: `-214265.7` (`[-477995.3, -70255.2]`, p=0.0)

## 2. LLM Judge vs Deterministic Gate/Gold Verdict Agreement (NOT Human Blind Annotation, N=30)

- **重要口径声明**：本节测量的是独立 DeepSeek Judge (`temperature=0`, 盲测 `status`) 与 Phase-5 确定性 Evidence/Numeric Gate 判决之间的吻合度（15 `ok` + 15 `failed`, `seed=42`），**并非人工双盲标注 κ**；已同步导出人工盲审底稿 `2026-12-06_judge_calibration_30q_worksheet.json` 供人工复核。
- **Raw Agreement**: `0.5000` (15/30)
- **Expected Chance Agreement**: `0.5000`
- **Cohen kappa**: `0.0000`
- **Confusion Matrix (Ref=Gate `ok`=1 / `failed`=0)**: `TP=9`, `FP=9`, `TN=6`, `FN=6`
