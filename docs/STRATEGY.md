# 项目方向与核心取舍（STRATEGY）

## 1. 核心目标

把 `RiskAgent-AgenticRAG` 打磨成一个经得起评测检验的金融高可信 RAG 系统。在合规与风控问答场景中，真正决定可用性的不是模型自主多步规划有多花哨，而是以下 5 件事：

1. **检索召回准**：覆盖术语、缩写、条款编号与 PDF 表格数值。
2. **证据链硬**：每段结论绑定 `chunk_id` 与原文片段，缺证据或数字无出处时宁可拦截。
3. **规则门禁稳**：用确定性代码守住底线，不把发布判定交由主观模型打分。
4. **评测可复现**：检索指标、生成指标、门禁拦截率与耗时/成本独立核算。
5. **工程可运维**：精简容器体积（零本地 `torch` 依赖），Milvus Lite + Redis + k3s 开箱部署。

---

## 2. 做与不做

| 我们坚持做的 | 我们主动不做的 |
|---|---|
| 固定 LangGraph 有限状态机作默认主链 | 不把自由 Tool-Calling 循环作为生产默认路径 |
| 自研确定性三道门禁（Refusal / Evidence / Numeric） | 不用外部 `ragas` 库或 `LLMJudge` 做上线门禁裁决 |
| 纯提示词/结构化工具做受控检索与数值查询 | 不做模型微调、SFT 或 RLHF 后训练组件 |
| 规则分块 v2 + `pdfplumber` 表格提取 | 不使用高耗时、无统计收益的 LLM 语义分块 |
| 保留历史负向实验与真实误杀数据 | 不隐藏召回短板或只挑满分样本对外展示 |

---

## 3. 关键架构取舍与数据依据

### 3.1 为什么生产默认 `AGENTIC_MODE=false`（Fixed Workflow vs Agentic Loop）

2026-12-16 在 `deepseek-v4.1-flash-1214` 上进行的 20 题分层 A/B 对照给出明确结论：
- `fixed_workflow`：Gate 通过率 **80.00%**，`Recall@5 = 0.7500`，延迟 `P50 = 4.64s`，平均消耗 **2,232.1 tokens/题**。
- `agentic_rag`：虽然具备 `hybrid_search`、`numeric_risk_lookup`、RRF 合并与 1 轮自修复，在 `q25`、`q37`、`q54` 三道难题反超，但整体 Gate 通过率仅 **55.00%**（9 题被门禁拦截），`P50 = 7.14s`，平均消耗 **13,638.9 tokens/题（6.1 倍）**。
- **取舍**：在金融问答这类“确定性高于探索性”的任务上，可控状态机比自由工具循环稳得多。项目保留 `agentic_rag_runner.py` 供实验和对照，生产维持 `AGENTIC_MODE=false`。

### 3.2 为什么 `LLMJudge` 仅作辅助诊断（Deterministic Gates vs LLM-as-a-Judge）

30 题校准对比（`15 ok + 15 failed`）显示，独立 DeepSeek Judge 与确定性门禁的原始一致率为 `73.33% (22/30)`，但 **`Cohen κ = 0.0698`**（其中 15 条门禁拦截的回答里有 6 条被 Judge 放行）。这证明 LLM Judge 对“数字缺出处、词面支撑不足”过于宽容，因此代码中将其明确标记为 `gating_eligible=False`，线上拦截与发布门禁完全依赖确定性规则。

### 3.3 为什么放弃重型预处理（Contextual Retrieval & LLM Chunking）

- **LLM 分块**：2026-10 干净归因评测显示各项指标略低于规则分块 v2，且大 PDF 串行分块耗时过长，已设为 `RISKAGENT_USE_LLM_CHUNKING=false`。
- **Contextual Retrieval**：虽然在代码和索引 schema 中保留了 `context_brief` 与 `contextual_bm25_mode` 接口，但实测三类变体对当前 Embedding 与检索链没有带来足够净收益，默认维持 `off`。
- **Summary / HyDE 权重**：k3s 生产配置将 `RISKAGENT_STEP3_SUMMARY_WEIGHT` 和 `HYDE_WEIGHT` 设为 `0.0`，避免低质量派生文本干扰 `query_rrf_score` 主序。

### 3.4 模型栈收敛：从复杂长推理到高性价比快模型

经过多轮切换与对比，当前统一采用阿里云百炼 `deepseek-v4.1-flash-1214`（关闭思考模式 `enable_thinking=False`）+ `text-embedding-v4` (`dim=1024`) + 远程 `gte-rerank-v2`。实测 58 题全量 **P50 延迟从早期 20s+ 降至 3.94s**，同时保持 `0/58` 空回答、`numeric_consistency_score = 1.000` 与 `87.9%` 的严格门禁通过率。

---

## 4. 下一步务实改进方向

如果继续投入研发，优先级最高的不是增加更多 Agent 工具，而是：
1. **补齐人工盲审基准**：由人工完成 `2026-12-16_bailian_flash1214_judge_calibration_30q_worksheet.json` 标注，建立真实的人机一致率参照。
2. **提升表内检索与重排精度**：针对 `retrieval_recall_at_5 = 0.707` 和远程重排负增益（`-0.069`）现象，分析未命中题目与表格文本切分边界。
3. **轻量语义验证**：探索低成本、确定性可控的局部 NLI 核验，降低 `evidence_not_supporting` 误伤并识别“词面重合但语义反转”的对抗样本。
