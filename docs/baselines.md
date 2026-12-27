# 早期评测记录

[AgenticRAG 首页](../README.md) · [文档索引](README.md) · [完整旧版表格](https://github.com/Zheng-Chuan/RiskAgent-AgenticRAG/blob/2bf0cc0c86d923460261f93e15f23f4830584302/README.md#L160)

2026 年 12 月，固定工作流与 Agent 在 20 个问题上的 Recall@5 同为 0.75，门禁通过率分别为 80% 和 55%。这组结果支持保留固定工作流作为默认路径。原始实验规模有限，不能由此推断所有任务上固定流程都更好。

| 要核实的问题 | 对照与证据 |
|---|---|
| 追加检索是否有收益 | [20 题配对与裁判校准](evaluations/2026-12-16_bailian_flash1214_agentic_ab_and_judge_calibration.md)。逐题看谁改善、谁退化 |
| 门禁与语义裁判是否一致 | [58 题报告](evaluations/2026-12-18_bailian_flash1214_58q_full_report.md)。门禁通过 49/58，语义通过 48/58，两者判断一致 41/58 |
| 均值过线是否足够 | 同一报告中 Recall@5 均值 0.707，95% 区间下界 0.586，未达到当时 0.60 的下界门槛 |
| 怎样核对泛化与稳定性 | [历史独立样本报告](evaluations/2026-12-17_bailian_flash1214_heldout_24q_report.md) · [15 个场景各 3 次](evaluations/2026-12-18_bailian_flash1214_passk_15x3.md) · [人工标注校准](evaluations/2026-12-17_bailian_flash1214_binary_judge_calibration.md) |
| 怎样平衡拦截和误拒 | [间接指令注入](evaluations/2026-12-16_bailian_flash1214_indirect_injection_report.md) · [安全对抗及良性难例](evaluations/2026-12-18_bailian_flash1214_redteam_45_report.md) |

表中保留当时的阈值和样本口径。后续开发集成绩按各自版本单独记录。
