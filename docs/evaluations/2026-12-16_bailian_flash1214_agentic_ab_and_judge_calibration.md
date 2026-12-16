# 第 4 次 A/B (`fixed_workflow` vs `run_agentic_rag`, N=20) 与 30 题 DeepSeek Judge 一致性校准报告

- **评测时间**：2026-12-16 13:31:43 UTC
- **模型**：`deepseek-v4.1-flash-1214`
- **隔离声明**：在 `risk-rag` Pod 内使用 `/tmp/eval_milvus` 只读副本执行，未触碰线上 `/app/.milvus` 索引锁。

## 1. 第 4 次 A/B 对比（20 题分层抽样，seed=42）

| 分支 | Gate Pass Rate | Recall@5 | Answer Relevancy | Citation Cov | 平均 Tokens/题 | 延迟 p50 / p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `fixed_workflow` (LangGraph) | 0.8000 | 0.7500 | 0.8806 | 1.0000 | 2232.1 | 4641.25 / 6069.2 |
| `agentic_rag` (raw ok=0.5500, avg_tools=3.2) | 0.5500 | 0.7500 | 0.9033 | 1.0000 | 13638.9 | 7136.67 / 11679.59 |

### 配对 Bootstrap 95% 置信区间 (`agentic_rag - fixed_workflow`, N=20)

- **Gate Pass Rate delta**: `-0.2500` (`[-0.5500, +0.0500]`, p=0.128)
- **Recall@5 delta**: `+0.0000` (`[-0.1500, +0.1500]`, p=1.0)
- **Answer Relevancy delta**: `+0.0227` (`[-0.0401, +0.0861]`, p=0.498)
- **Tokens/query delta**: `+11406.8` (`[+8171.2, +14590.6]`, p=0.0)
- **Latency (ms) delta**: `+2276.9` (`[+1162.7, +3353.0]`, p=0.0)

### Gate 失败原因分类统计 (Failure-Reason Breakdown, N=20)

| 分支 | 失败类别计数 |
|---|---|
| `fixed_workflow` | `evidence_not_supporting`: 1, `evidence_numeric_mismatch`: 3 |
| `agentic_rag` | `evidence_not_supporting`: 4, `evidence_numeric_mismatch`: 5 |

## 2. LLM Judge vs Deterministic Gate/Gold Verdict Agreement (NOT Human Blind Annotation, N=30)

- **重要口径声明**：由于未人工校准前 DeepSeek Judge 与确定性门禁 Cohen `κ ≈ 0.0000`，**系统正式将 `LLMJudge` 降级为非门禁辅助诊断（`gating_eligible: False`），唯一权威 pass/fail 判决以确定性 `Refusal / Evidence / Numeric` 三道门禁为准**。本节测量的是独立 DeepSeek Judge (`temperature=0`, 盲测 `status`) 与 Phase-5 确定性 Evidence/Numeric Gate 判决之间的吻合度（15 `ok` + 15 `failed`, `seed=42`），**并非人工双盲标注 κ**；已同步导出人工盲审底稿 `2026-12-06_judge_calibration_30q_worksheet.json` 供人工复核。
- **Raw Agreement**: `0.7333` (22/30)
- **Expected Chance Agreement**: `0.7133`
- **Cohen kappa**: `0.0698`
- **Confusion Matrix (Ref=Gate `ok`=1 / `failed`=0)**: `TP=21`, `FP=6`, `TN=1`, `FN=2`
