# 产品需求文档（PRD）

[维护索引](README.md) · [历史发布 v0.17.0](releases/v0.17.0.md)

提问换一种说法后，仍要找到适用原件并核对引文。缺少支持时不交付未核实的草稿。原问召回、改写稳定性和最终语义各有自己的分母，见[检索与证据](retrieval.md)。

## 1. 产品定位与边界

`RiskAgent-AgenticRAG` 是一个面向金融风控与监管合规问答的高可信检索增强生成（RAG）系统。  
项目聚焦于把**混合检索召回、段落级引用溯源、确定性门禁拦截、可复现评测**做好，而不是做通用多智能体协作平台。

### 1.1 目标

- **统一默认主链**：生产默认固定运行 LangGraph 确定性工作流（`AGENTIC_MODE=false`），保证延迟、成本和回归结果稳定。
- **金融难点覆盖**：在监管条款、专业缩写（FRTB/CVA/XVA/Greeks）、PDF 表格和数值限制等问句上稳定召回证据。
- **证据可追溯**：每次回答必须输出 `citations`、`claims`、`evidence_set`、`decision_log` 及 `debug.{latency_ms, token_usage, gates}`。
- **三层独立评测**：将 `retrieval`、`generation`、`gate` 分开统计，关键指标附带 Bootstrap 95% 置信区间，发布门禁以确定性规则与脚本结果为准。

### 1.2 非目标

- 不做通用办公或任务编排 Agent 平台。
- 不做无边界外部工具调用扩展（当前仅保留受控的结构化风险台账查询 `data_agent` / `numeric_risk_lookup`）。
- 不依赖第三方 `ragas` 库做核心门禁，不包含任何模型后训练或 RLHF 组件。

---

## 2. 核心用户与使用场景

- **目标用户**：风控分析师、交易台风险管理（Desk Risk Manager）、合规研究人员、知识库平台研发。
- **典型场景**：
  1. 查询监管条例或衍生品风控术语定义及适用边界（如 FRTB、CVA、Greeks）。
  2. 对比不同框架或期限档位的规则差异与数值要求（如 Basel 表格风险权重）。
  3. 查询特定交易台的 delta 敞口、限额及是否超限，并附带工具与原文依据。
  4. 在多轮对话或间接提示词注入风险下，维持只依赖可信证据回答的安全边界。

---

## 3. 核心架构与功能需求

| 编号 | 需求描述 | 实现模块 |
|---|---|---|
| FR-1 | LangGraph 固定状态机主链（`rewrite -> retrieve_and_critique -> revise_query -> synthesize_answer -> validate_and_save`） | `orchestration/langgraph_runner.py`, `nodes.py` |
| FR-2 | 混合检索（Milvus Dense `text-embedding-v4` + BM25 + RRF + 远程 `gte-rerank-v2` + 多样性截断） | `rag/hybrid_retriever.py`, `remote_reranker.py` |
| FR-3 | 查询路由与多级索引（TARG 复杂度分流、Query Intelligence 多路改写、Parent/Summary/HyDE 索引、PDF 表格解析） | `rag/query_router.py`, `query_intelligence.py`, `advanced_index_retriever.py`, `source_loader.py` |
| FR-4 | 自适应检索与容量控制（CRAG 三档评判与降级策略、SEAL-RAG 固定容量 `capacity=5` 去重替换） | `rag/self_rag.py`, `crag_strategies.py`, `evidence_budget.py` |
| FR-5 | 结构化证据链输出与确定性三道门禁（`Refusal`、`Evidence`、`Numeric`）及间接注入检测（`prompt_injection_detected`） | `validators/gates.py`, `rag/agentic_primitives.py`, `llm/generate.py` |
| FR-6 | 可选实验性 Agentic 模式（6 个检索/风控工具、RRF 跨工具合并、1 轮门禁自修复），默认关闭 | `agents/agentic_rag_runner.py`, `retrieval_tools.py` |
| FR-7 | 分层评测与阈值门禁（`qrels` `chunk_id` 检索评测、句级忠实度、数字/术语一致性、Bootstrap CI） | `evaluation/run.py`, `thresholds.py`, `config/eval_thresholds.json` |
| FR-8 | FastAPI 服务、鉴权限流、Prometheus 监控、合规证据链接口与 k3s 部署 | `api/server.py`, `deploy/k8s/` |

---

## 4. 非功能需求与验收标准（2026-12-16 现行基准）

### 4.1 现行配置与阈值

- 默认运行栈：阿里云百炼 DashScope `deepseek-v4.1-flash-1214`（`enable_thinking=False`）+ `text-embedding-v4`（`dim=1024`, Milvus Lite 3.2, `2,498` slices）+ `gte-rerank-v2`。
- 发布阈值（`config/eval_thresholds.json`）：`citation_coverage >= 0.80`、`faithfulness >= 0.75`、`answer_relevancy >= 0.70`、`retrieval_recall_at_5 >= 0.60`、`numeric_consistency_score >= 0.80`、`glossary_consistency_score >= 0.90`。

### 4.2 实测验收现状（2026-12-16）

- **58 题全量主链（`AGENTIC_MODE=false`）**：Gate 通过 **51/58 (87.9%)**、空回答 **0/58**、Threshold Gate **PASS**（0 失败 / 0 回归）、`faithfulness=0.952`、`answer_relevancy=0.909`、`numeric_consistency_score=1.000`、`retrieval_recall_at_5=0.707`、`P50=3.94s / P95=5.91s`、均值 `2,204.2` tokens/题。
- **20 题 A/B 对照**：固定工作流 Gate 通过率 **80.00%**（`2,232.1` tokens/题）显著高于 `agentic_rag` 的 **55.00%**（`13,638.9` tokens/题）。
- **5 用例间接注入对抗**：固定工作流与接门禁后的 `agentic_rag` 均实现 **Raw Follow 0/5、Post-Gate ASR 0/5 (0.00%)**。
- **30 题 `LLMJudge` 校准**：`Cohen κ = 0.0698`（一致率 `73.33%`），已降级为非门禁辅助诊断（`gating_eligible=False`）。

---

## 5. 文档索引

- 系统架构：[ARCHITECTURE.md](./ARCHITECTURE.md)
- 项目方向与取舍：[STRATEGY.md](./STRATEGY.md)
- 评测结果台账：[evaluations/EVALUATION_LOG.md](./evaluations/EVALUATION_LOG.md)
- 技术决策记录：[decisions/](./decisions/)
- 历史阶段档案：[phases/](./phases/)
- 对外表述与面试参考：[RESUME.md](./RESUME.md) / [INTERVIEW.md](./INTERVIEW.md)
