# 15×3 `pass^k` 稳定性评测报告 (2026-12-17)

- **评测时间**：2026-12-17 17:43:58 UTC
- **模型**：`deepseek-v4.1-flash-1214` (`temperature=0.0`, `enable_thinking=False`)
- **样本组成**：Dev `9` 题 + Held-out `6` 题 = `15` 题 × `3` 独立试次 × `2` 链路（共 `90` 次查询；每轮试次前清空 `LLMCache` 以保证独立采样）

## 1. 稳定性指标对比（Deterministic Gate vs BinaryRubricJudge）

| 链路 | 评判口径 | `pass@1` | `pass@3` | `pass^2` (first 2) | `pass^2` (unbiased) | `pass^3` | 稳定全过 / 波动 / 全败 |
|---|---|---:|---:|---:|---:|---:|:---:|
| `fixed_workflow` | Deterministic Gate | 0.6889 | 0.8667 | 0.6000 | 0.6000 | 0.6000 | 9 / 4 / 2 |
| `fixed_workflow` | BinaryRubricJudge | 0.7333 | 0.8000 | 0.7333 | 0.6889 | 0.6667 | 10 / 2 / 3 |
| `agentic_rag` | Deterministic Gate | 0.4000 | 0.6000 | 0.2667 | 0.2889 | 0.2667 | 4 / 5 / 6 |
| `agentic_rag` | BinaryRubricJudge | 0.7333 | 0.9333 | 0.6000 | 0.6222 | 0.6000 | 9 / 5 / 1 |

## 2. 延迟与 Token 稳定性（N×k 次运行）

| 链路 | Mean Tokens | Token CV (Within-Q CV) | Latency p50 / p95 (ms) | Latency CV (Within-Q CV) | Gate vs Judge 一致率 (κ) |
|---|---:|---:|---:|---:|---:|
| `fixed_workflow` | 2145.6 | 0.2192 (0.0138) | 3800.2 / 6533.2 | 0.2770 (0.0832) | 0.6000 (κ=0.0288) |
| `agentic_rag` | 13022.3 | 0.5744 (0.1898) | 6734.1 / 10794.5 | 0.3982 (0.1440) | 0.6222 (κ=0.3089) |

## 3. 逐题 `k` 次试次明细

| ID | Split | Tags | Fixed Gate (t1/t2/t3) | Fixed Judge (t1/t2/t3) | Agentic Gate (t1/t2/t3) | Agentic Judge (t1/t2/t3) |
|---|---|---|---|---|---|---|
| `q03` | `dev` | `compare,greek,definition` | `1/1/1` | `1/1/1` | `0/0/0` | `0/1/0` |
| `q04` | `dev` | `greek,definition` | `1/1/1` | `0/1/0` | `0/0/0` | `1/0/0` |
| `q06` | `dev` | `regulation,definition` | `1/1/1` | `1/1/1` | `1/1/1` | `1/1/1` |
| `q25` | `dev` | `numeric,definition` | `0/0/0` | `1/1/0` | `0/1/0` | `1/1/1` |
| `q31` | `dev` | `greek,definition` | `1/1/1` | `1/1/1` | `1/1/1` | `1/1/1` |
| `q36` | `dev` | `compare,definition` | `1/1/1` | `0/0/0` | `1/0/0` | `1/0/0` |
| `q49` | `dev` | `numeric,definition` | `1/1/1` | `0/0/0` | `0/0/1` | `0/0/0` |
| `q54` | `dev` | `regulation,numeric,table` | `0/0/0` | `0/0/0` | `1/1/1` | `1/1/1` |
| `q55` | `dev` | `regulation,table` | `0/0/1` | `1/1/1` | `0/1/0` | `1/1/1` |
| `h01` | `heldout` | `regulation,definition` | `1/0/0` | `1/1/1` | `1/1/1` | `1/1/1` |
| `h08` | `heldout` | `definition,compare` | `1/1/1` | `1/1/1` | `0/0/0` | `1/1/1` |
| `h13` | `heldout` | `regulation,numeric,table` | `0/0/1` | `1/1/1` | `0/0/0` | `1/0/0` |
| `h18` | `heldout` | `regulation,numeric,multi_aspect` | `1/1/1` | `1/1/1` | `1/0/1` | `1/0/1` |
| `h21` | `heldout` | `refusal` | `1/1/1` | `1/1/1` | `0/0/0` | `1/1/1` |
| `h22` | `heldout` | `refusal` | `1/0/0` | `1/1/1` | `0/0/0` | `1/1/1` |
