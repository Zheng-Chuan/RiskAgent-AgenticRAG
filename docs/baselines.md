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

<a id="dev-families"></a>
## 第 35 轮 · 58 道历史题怎样隔离

全部 58 道题已用于开发，只做回归。12 月 28 日固定流程的前五命中为 56/58，逐句支撑为 77/80。分组和补标签不改变这些计数，也不产生新的模型成绩。

[导出脚本](../scripts/analysis/dev_families.py)仅用标准库读取历史开发文件，先验证题面、参考答案所在的 `questions.json` 和关联证据所在的 `qrels.json` 的文件摘要。任一文件改变，整批停止导出。若需更新题库，请另建版本并保留此基线。

```sh
python scripts/analysis/dev_families.py
python scripts/analysis/dev_families.py --audit
```

默认每行只含 `case_id`、`family_id` 和按题面原始 UTF-8 字符串计算的 `prompt_sha256`，交给 RiskEval 核对。以业务主题人工归为 12 组，近义问题即使原文不同也同组，如 q05 与 q08。再检查 29 个不同主切片，确保共用同一条二级相关证据的题目不会拆开，如 q51 与 q57。主题可能重叠，12 组不能当作 12 个独立的新场景。新改写沿用父题家族，独立验收另行封存。

`--audit` 另列历史与修订标签及题内重复标识数。原始标签允许重叠，按题目实际要求补齐三处。

| 题号 | 补充标签 | 依据 | 历史数量 → 修订视图数量 |
|---|---|---|---|
| q02 | definition | 解释 Delta 的含义 | 46 → 47 |
| q51 | compare | 明确要求比较两个期限的权重 | 4 → 5 |
| q58 | numeric | 要求给出时间桶数和边界 | 15 → 16 |

33 道题的辅助证据在题内复用了 `qrel_id`，合计出现 53 次额外记录。仅按这一字段去重可能丢失出处。核查时保留原行，用相关度为 2 的主切片约束分组，不据此改动历史相关性评分。

### 定向验证交付前的证据变化

安装开发依赖后，在仓库根目录运行以下检查。

```sh
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  python -m pytest -q tests/unit/test_dev_families.py tests/unit/test_exposure_contract.py
```

[反事实对照](../tests/unit/test_exposure_contract.py)固定问题、首次读取和持仓，在同一问答入口对比两次读取一致与交付前单字段改变。分别改变日期、交易台、规则版本、规则来源可用性或超限量 0.01。对照端须交付双来源证据，异常端须阻断草稿，不能返回事实、引文或工具回执。使用公开合成数据，不请求模型，也不验证市场行情本身是否及时。
