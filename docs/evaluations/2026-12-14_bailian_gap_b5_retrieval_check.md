# 2026-12-14 GAP-B5 检索专项复测报告 (`moderate` 路由恢复完整 `retriever.invoke`)

- **评测范围（严格局部复测）**：针对 `GAP-B5` 修复（`src/riskagent_agenticrag/orchestration/nodes.py` 与 `deploy/k8s/01-configmap.yaml` 增加 `RISKAGENT_SKIP_FANOUT_FOR_MODERATE` 开关，k3s 设为 `"false"` 以允许首轮 `moderate` 查询走完整 `retriever.invoke`），在 `volc-ecs` `k3s` `risk-rag` Pod 中针对 58 题全量检索（`max_rounds=1`，zero-LLM 检索复测，跳过生成与 Judge LLM 调用）。
- **核心结果**：
  - `N`: `58`
  - `Hits@5`: **`42 / 58`**
  - `Recall@5`: **`0.7241`**（较修复前 Wave 1 端到端全量的 `40/58 = 0.6897` 提升 `+0.0344`）
  - 95% Bootstrap CI: **`[0.6034, 0.8276]`**（`ci95_low = 0.6034 >= 0.60`，修复前为 `0.5690 < 0.60`）
  - `MRR`: **`0.6293`**
  - Misses (`16`): `q04, q11, q13, q17, q18, q19, q22, q30, q42, q47, q48, q52, q53, q55, q56, q58`
- **边界说明**：本次复测验证检索链路在 `RISKAGENT_SKIP_FANOUT_FOR_MODERATE=false` 下的单轮检索命中率与 95% 置信下界已达标（`>= 0.60`），未重复运行 58 题端到端 LLM 生成与 Ragas/Gate 评判。
