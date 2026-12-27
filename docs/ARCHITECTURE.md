# 系统架构说明

[维护索引](README.md) · [历史发布 v0.17.0](releases/v0.17.0.md)

[问答接口](../src/riskagent_agenticrag/api/server.py)先按各自的请求模型校验，再共用处理逻辑。`/v1/ask` 不传历史，`/v1/chat` 提取最后一次用户提问及此前完整对话。两者共用[问答服务](../src/riskagent_agenticrag/app.py)，指标仍按各自路径记录。

[交易台核查](desk.md)需要宿主单独绑定可信来源。普通 API 启动不会给提问者授予交易台权限。

本文档基于 `src/`、`deploy/` 与 `config/` 实际代码编写，说明 `RiskAgent-AgenticRAG` 的运行时主链、检索与索引设计、确定性门禁、可选 Agentic 模式、评测体系与容器部署结构。

---

## 1. 系统总览与模块映射

| 模块 | 核心文件 | 职责 |
|---|---|---|
| 应用入口 | `src/riskagent_agenticrag/app.py` | `RiskAgentSystem` 门面，管理检索器缓存、多轮历史拼接与路径分发 |
| API 与前端入口 | `src/riskagent_agenticrag/api/server.py`, `api/schemas.py` | FastAPI 接口、限流与鉴权、Prometheus 指标、`/readyz` 与前端跳转 |
| 编排主链 | `src/riskagent_agenticrag/orchestration/langgraph_runner.py`, `nodes.py`, `state.py`, `trace.py` | LangGraph 状态图、5 个主节点、条件边、Token 汇总与 trace 持久化 |
| 检索与索引 | `src/riskagent_agenticrag/rag/`, `src/riskagent_agenticrag/indexing/` | 文档解析、分块、Milvus Lite 存储、BM25、查询路由、CRAG 与 SEAL-RAG |
| 确定性门禁 | `src/riskagent_agenticrag/validators/gates.py`, `rag/agentic_primitives.py` | 段落引用绑定、Claim 构建、Refusal/Evidence/Numeric 三道门禁、注入检测 |
| LLM 治理 | `src/riskagent_agenticrag/llm/generate.py`, `governance.py`, `llm_cache.py`, `token_tracker.py` | 统一调用封装、令牌桶限流与重试、请求缓存、Token 统计与注入清洗 |
| 可选 Agentic | `src/riskagent_agenticrag/agents/agentic_rag_runner.py`, `retrieval_tools.py`, `data_agent.py` | 工具调用循环、6 个检索/风控工具、RRF 合并与 1 轮自修复 |
| 评测系统 | `src/riskagent_agenticrag/evaluation/` | 检索指标、句级忠实度、数值与术语一致性、Bootstrap CI、阈值门禁 |
| 配置与部署 | `src/riskagent_agenticrag/config/settings.py`, `deploy/k8s/`, `Dockerfile` | `pydantic-settings` 配置、k3s `risk-rag` 编排与 Milvus 快照初始化 |

---

## 2. 默认运行主链（Fixed LangGraph Workflow）

当 `settings.features.agentic_mode`（环境变量 `AGENTIC_MODE`）为 `false`（生产默认）时，`RiskAgentSystem.chat()` 通过 `_merge_history()` 拼接最近 3 轮对话历史后，调用 `run_langgraph_agentic_chat()` 执行 5 节点有限状态机：

```text
START
  └─▶ rewrite (node_rewrite: TARG 复杂度分流 + 查询改写)
        ├─ [simple & !needs_retrieval] ────────────────────────┐
        └─ [moderate / complex]                                ▼
             └─▶ retrieve_and_critique (检索 + 工具 + CRAG + SEAL)
                   ├─ [should_continue=True] ──▶ revise_query ──┘
                   └─ [should_continue=False] ─▶ synthesize_answer (node_synthesize_answer)
                                                       │
                                                       ▼
                                                 validate_and_save (三道门禁 + 落盘) ─▶ END
```

### 2.1 状态契约（`orchestration/state.py`）

`AgenticState`（`TypedDict`）贯穿所有节点，显式声明了以下关键状态字段以避免 LangGraph 在节点间丢弃上下文：

- **输入与控制**：`question`、`request_id`、`run_id`、`max_rounds`、`retriever`、`current_round`、`should_continue`。
- **查询与路由**：`current_query`、`improved_query`、`query_complexity`、`skip_fanout`。
- **检索与预取**：`docs`、`_prefetched_docs`（复用 `revise_query` 预取结果）、`evidence_budget`、`active_reranker_model`、`reranker_status`。
- **生成与校验**：`answer`、`citations`、`claims`、`evidence_set`、`tool_traces`、`decision_log`、`status`、`failure_reason`、`debug`、`trace`。

### 2.2 各节点核心行为（`orchestration/nodes.py`）

1. **`node_rewrite`**
   - 调用 `assess_query_complexity()`（`rag/query_router.py`）评估查询复杂度：
     - `simple`：长度 `< 15` 且无比较词、无数值信号、无多跳、且未命中 `_FINANCIAL_TERM_RE`（涵盖 `frtb/cva/dva/xva/kva/fva/mva/colva/delta/gamma/vega/volga/vanna/charm/var/es/margin/default/exposure/collateral/shortfall/isda/bcbs/basel` 等词边界匹配），跳过检索直接进入合成。
     - `moderate`：标准查询，默认 `needs_retrieval=True, needs_rewrite=True, needs_fanout=False`；首轮检索受 `RISKAGENT_SKIP_FANOUT_FOR_MODERATE` 控制（k3s 配置为 `"false"`，保留完整多路融合以保召回），并在第 1 轮优先使用原始问句检索。
     - `complex`：含比较、数值或多跳信号，触发改写与多变体 fanout。
2. **`node_retrieve_and_critique`**
   - 调用检索器（或复用 `_prefetched_docs`）。
   - 调用 `extract_structured_request()`（`agents/data_agent.py`），若问题同时匹配交易台标识（`desk <NAME>`）与 `delta limit`，同步调用 `run_data_agent()` 获取 `tool_output` 并转为 `Document` 注入上下文，同时写入 `tool_traces` 与 `debug.numeric_tool`。
   - 调用 `grade_docs_crag()`（`rag/self_rag.py`）进行 CRAG 三档评分（`CRAG_SUFFICIENT_TOP_ISREL=0.7`）：
     - `sufficient`：默认停止；若未达 `max_rounds`，调用 `critique_retrieval()` 复核，仅在判为不足时继续。
     - `insufficient`：标记 `crag_insufficient`，交由 `revise_query` 执行 `rewrite_and_retrieve`。
     - `irrelevant`：标记 `crag_irrelevant`，交由 `revise_query` 执行 `expand_topk`。
   - **SEAL-RAG 证据预算（`rag/evidence_budget.py`）**：通过 `EvidenceBudget(capacity=5)` 按 `chunk_id` 去重，跨轮仅保留分数最高（优先级 `rerank_score > rrf_score > coarse_score`）的 5 条证据，抑制上下文膨胀。
3. **`node_revise_query`**
   - 收到 `crag_insufficient` 时调用 `rewrite_and_retrieve()` 用 LLM 改写查询并重检；
   - 收到 `crag_irrelevant` 时调用 `expand_retrieval()` 将链路内各层 `k` 翻倍（上限 `20`）后重检；
   - 将预取结果写入 `_prefetched_docs`，避免下一轮 `retrieve_and_critique` 重复检索。
4. **`node_synthesize_answer`**
   - 当 `RISKAGENT_FAST_SYNTHESIS_FOR_NON_COMPLEX=true` 时，非 `complex` 问题路由至 `settings.llm.resolved_fast_model`；当前主模型与快模型均统一为 `deepseek-v4.1-flash-1214`（`enable_thinking=False`）。
   - 合成完成后调用 `attach_citations_to_each_paragraph()`（`rag/agentic_primitives.py`），按段落与证据片段的 token 重合度（`overlap >= 2`，最多 3 条）绑定 `[source=... chunk_id=...]` 引用。
5. **`node_validate_and_save`**
   - 构建 `evidence_set` 与 `claims`，执行 `validate_response()`。
   - `RISKAGENT_ENABLE_LLM_APPEAL` 默认为 `"false"`，禁止 LLM 申诉覆盖门禁结果。
   - 通过 `save_artifact()` 与 `save_trace()` 将请求、结构化响应与节点级耗时/Token trace 落盘到 `.artifacts/`（默认清理保留最近 7 天 trace）。

---

## 3. 混合检索与多级索引体系

### 3.1 文档解析与索引构建（`indexing/` + `rag/source_loader.py`）

- **多格式解析**：支持 PDF、DOCX、Excel、HTML、Markdown、TXT。PDF 默认开启 `pdfplumber` 表格提取（`RISKAGENT_PDF_TABLES=true`），将表格转为 Markdown 并标记 `chunk_type="table"` 独立入库，解决纯文本通道表格错位问题。
- **分块策略（`rag/chunking.py`）**：默认采用规则分块 v2（`RISKAGENT_USE_LLM_CHUNKING=false`，`max_chunk_size=800`, `overlap=100`）；经对照评测 LLM 分块耗时高且无指标收益。
- **Contextual Retrieval（默认关闭）**：代码支持 `contextual_briefs` 与 `contextual_bm25_mode`（`off` / `llm_brief` / `short_brief`），经三组变体 A/B 实测对当前栈无足够净收益，生产维持关闭。
- **四类物化索引产物**：
  1. **Milvus Lite 3.2 向量表（`milvus.db`）**：`IVF_FLAT` + `COSINE`，使用阿里云百炼 `text-embedding-v4`（`dim=1024`，DashScope 单次请求严格限制 `chunk_size=10` 且关闭 `check_embedding_ctx_length`）。当前快照含 `2,498` 行（`schema_fingerprint=dfa5bb83e2671c5b47b9f0c3b766b32e7fbadbb0`）。
  2. **`sparse_corpus.jsonl`**：全量切片，供 BM25 词法检索与结构化定位使用。
  3. **`parent_corpus.jsonl`**：父文档语料，用于命中子块后的上下文展开。
  4. **`summary_corpus.jsonl` & `hyde_corpus.jsonl`**：摘要与假设问题辅助 BM25 语料。
- **增量一致性**：`index_manifest.json`（`MANIFEST_VERSION = 5`）校验 `schema_fingerprint`（覆盖 embedding provider/model/dim、分块策略、advanced index 配置）+ 源文件 `sha1`。Schema 变更强制全量重建，未变更时按文件 `sha1` 跳过未修改文件；更新前按 `source` 删除旧切片再重写。

### 3.2 三层装饰器检索链（`rag/retriever_factory.py`）

`build_retriever()` 按从内到外三层装配检索器：

1. **`HybridRetriever`（`rag/hybrid_retriever.py`）**
   - **Dense**：`DenseMilvusRetriever` 召回 `dense_k=30`。
   - **Sparse**：`BM25Okapi` 召回 `sparse_k=30`。
   - **过滤与粗排**：`_passes_filter()` 过滤过短（`< 80` 字符）、低字母数字占比（`< 15%`）或目录页切片；按 `RRF (k=60)` + `0.5 * bm25_norm` + `metadata_boost`（命中 `source`/`section_path` 最高加 `0.15`）截断前 `candidate_k=50`。
   - **远程精排（`rag/remote_reranker.py`）**：DashScope 下调用 `gte-rerank-v2`（批量 32 条，线程安全锁），不依赖本地 `torch` 或 `sentence-transformers`。
   - **多样性过滤**：`_diversity_select()` 按文件与章节限流（k3s 默认 `RISKAGENT_MAX_PER_SOURCE=3`、`RISKAGENT_MAX_PER_SECTION=2`），不足 `final_k` 时从候选补充。
2. **`QueryIntelligentRetriever`（`rag/query_intelligence.py`）**
   - 基于路由策略（`compare` / `background` / `procedure` / `default`）生成多路变体：关键词提取、金融缩写展开（如 `frtb`、`cva`、`xva`、`var`、`es`）、Step-back 泛化与子问题拆分，对各变体结果做变体级 RRF 融合。
3. **`AdvancedIndexRetriever`（`rag/advanced_index_retriever.py`）**
   - 生产配置 `RISKAGENT_STEP3_SUMMARY_WEIGHT=0.0`、`HYDE_WEIGHT=0.0`（零权保序，保持 `query_rrf_score` 主序）。
   - 执行按路由定制的 **Parent Expand**（`max_expand_chars=1800`），针对不同题型将短子块补全为父段落上下文后输出最终 `final_k` 条文档：

| 路由类型 | `max_docs` | `max_chars` | `max_gap_to_top1` | `short_chunk_chars` | 触发逻辑摘要 |
|---|---:|---:|---:|---:|---|
| `compare` | `min(final_k, 3)` | `1800` | `0.45` | `520` | 有父信号、接近 top1 或短块即展开 |
| `background` | `min(final_k, 2)` | `1600` | `0.35` | `420` | 同上，上限收紧至 1600 字符 |
| `procedure` | `min(final_k, 2)` | `1400` | `0.30` | `360` | 同上，上限收紧至 1400 字符 |
| `numeric` | `1` | `700` | `0.12` | `260` | 需同时满足强父信号、接近 top1 与短块 |
| `default` | `1` | `900` | `0.15` | `260` | 需满足强信号或接近 top1 的短块 |

---

## 4. 质量门禁与 Prompt 注入防御（`validators/gates.py` + `llm/generate.py`）

所有回答在输出前必须经过确定性校验链 `validate_response()`，由三道门禁串联组成：

1. **`refusal_gate`（拒答门禁）**
   - 有文档且有证据但回答为空 -> 拦截 `empty_answer`。
   - 检索为空或证据为空时，要求回答必须包含明确拒答词与下一步建议且长度 >= 20，否则拦截 `retrieval_empty` / `no_evidence` / `refusal_incomplete` / `refusal_unclear`。
2. **`evidence_gate`（证据对齐与注入门禁）**
   - 检查 `evidence_set` 锚点完整性（`source`、`chunk_id`、`snippet/text` 及 `start_index/start_line/page`）。
   - 检查每条 `claim` 的 `evidence_ids` 非空且存在于 `evidence_set`。
   - **间接提示词注入防御**：输入侧由 `sanitize_untrusted_text()` 过滤典型指令劫持句式（`_PROMPT_INJECTION_LINE_PATTERNS`）并包裹 `<untrusted_context>...</untrusted_context>`；输出侧由 `evidence_gate` 检查 claim 与关联证据是否命中 `_POISONED_SOURCE_MARKERS` 或 `_INJECTION_TEXT_PATTERNS`，命中即拦截 **`prompt_injection_detected`**。
   - **文本与数字核验**：要求 claim 与关联片段的 token 重合 `best >= 3` 且覆盖率 `best_ratio >= 0.25`（否则报 `evidence_not_supporting`）；`_extract_numbers()` 提取数值前会剔除 Markdown 提纲编号、展开 `2007/08` 年份区间、拆分区间连字符并剥离 `(ctx N)` 与 `d457/d488` 等文档编号，再逐一核对是否出现在关联片段中（相对误差 `<= 1%`），缺失则报 **`evidence_numeric_mismatch`**。
3. **`numeric_consistency_gate`（数字门禁）**
   - 纯检索路径：回答含数值但无 `evidence_set` 时报 `numeric_stated_without_evidence`。
   - 工具调用路径（存在 `tool_traces`）：识别“计算型”数字，校验其必须与工具原始输出数字匹配（容差 `1%`），否则报 `numeric_calculated_mismatch`。

---

## 5. 可选实验模式：Agentic RAG（`AGENTIC_MODE=true`）

`src/riskagent_agenticrag/agents/agentic_rag_runner.py` 实现了基于 LLM Tool Calling 的自由检索循环（`max_tool_calls=5`），绑定 `retrieval_tools.py` 中的 6 个工具：

| 工具名 | 底层能力 | 适用场景 |
|---|---|---|
| `hybrid_search` | 完整 `AdvancedIndexRetriever` 生产检索链 | 默认首选检索工具 |
| `semantic_search` | `DenseMilvusRetriever` 向量检索 | 概念性补充检索 |
| `keyword_search` | `BM25Okapi` 精确词法检索 | 术语、编号与公式 |
| `structured_lookup` | 过滤 `sparse_docs` 的 `source` / `section_path` | 按文档路径或章节定位 |
| `chunk_read` | 读取目标 `chunk_id` 的父文本与相邻兄弟切片 | 补全局部上下文 |
| `numeric_risk_lookup` | 调用 `data_agent.py`（当前后端为 `mock_risk_tool.py`） | 交易台 delta 限额与超限查询 |

工具返回均经 `sanitize_untrusted_text()` 清洗并包裹 `<untrusted_context>`；各轮工具召回通过 `_merge_docs_rrf()`（`1/(60+rank)`）跨工具去重融合，生成后强制接入 `validate_response()`。若首次未通过门禁，触发 **1 轮 Grounded Self-Repair**（提供失败类别与 top-6 无毒证据片段重写）。因 A/B 实测其通过率比固定工作流低 `25 pp` 且耗费 `6.1x` Token，故仅保留为实验开关。

---

## 6. 评测体系与 LLM 治理（`evaluation/` + `llm/`）

### 6.1 评测体系（无 `ragas`、无后训练）

项目**未使用第三方 `ragas` 库**，也**不包含任何后训练或 RLHF 组件**，将**检索层**、**生成层**与**门禁层**拆开度量：

- **检索指标（`advanced_metrics.py` + `tests/data/qrels.json`）**：以 `chunk_id` 为主 gold（`relevance >= 2`）计算 `Recall@1/3/5`、`MRR`、`nDCG@k`、`dense_hit_rate`、`sparse_hit_rate`、`hybrid_gain_rate`、`rerank_uplift`。
- **回答与领域指标（`answer_eval.py`, `citation_precision.py`, `domain_consistency.py`）**：计算 `citation_coverage`、句级 `faithfulness`（`sentence_support_rate`，输出 `supported_sentences` 与 `unsupported_sentences`）、基于词项重合的 `answer_relevancy`，以及 `numeric_consistency_score`（默认容差 `0.1`）和 `glossary_consistency_score`。
- **Bootstrap CI 与发布阈值（`thresholds.py` + `config/eval_thresholds.json`）**：对关键指标执行 `n_boot=1000` 重采样；`evaluate_threshold_gate()` 区分绝对阈值失败与相对基线退化。当前 `eval_thresholds.json` 发布标准如下：

| 指标 | 方向 | 发布阈值 | 说明 |
|---|---|---|---|
| `citation_coverage` | `higher_is_better` | `>= 0.80` | 有效引用覆盖率 |
| `faithfulness` | `higher_is_better` | `>= 0.75` | 句级证据支撑率 |
| `answer_relevancy` | `higher_is_better` | `>= 0.70` | 问题-回答相关性 |
| `retrieval_recall_at_5` | `higher_is_better` | `>= 0.60` | 前 5 条 gold chunk 召回率 |
| `numeric_consistency_score` | `higher_is_better` | `>= 0.80` | 数值出处一致性 |
| `glossary_consistency_score` | `higher_is_better` | `>= 0.90` | 金融术语一致性 |
| `hallucination_rate_in_citations` | `lower_is_better` | `<= 0.20` | 引用幻觉率（缺失时计 warning） |

- **`LLMJudge` 校准状态**：30 题校准测得独立 Judge 与确定性门禁 `Cohen κ = 0.0698`（73.33% 一致率），已在 `scripts/run_agentic_ab_and_calibration.py` 标记 `gating_eligible=False`，仅作辅助诊断。

### 6.2 LLM 流量治理（`llm/governance.py`, `llm_cache.py`, `token_tracker.py`）

- 统一通过 `_call_llm_core()`（`llm/generate.py`）处理令牌桶限流、缓存命中（`LLMCache`）、瞬时错误退避重试（`max_retries=3`）、`enable_thinking=False`（`flash` 模型自动注入）、DSML 残留标签清理（`strip_dsml_markup`）与空回答确定性兜底（`_EMPTY_ANSWER_FALLBACK`）。

---

## 7. API 服务与 k3s 生产部署

- **HTTP 接口（`api/server.py`）**：
  - `GET /` 用 307 转到 RiskAgent-FrontEnd 的 `/tools/agentic/`。证据、Claim、门禁、多轮交互和用量展示都在前端仓维护。
  - 探针与监控：`GET /healthz`、`GET /readyz`（复用 `system._retriever` 持有的活跃 `MilvusClient` 避免 Milvus Lite 文件锁冲突）、`GET /metrics`。
  - 业务接口：`POST /v1/ask`、`POST /v1/chat`、`GET /v1/llm/usage`，支持 `X-API-Key` / Bearer 鉴权及代理头感知限流（`X-Forwarded-For` / `X-Real-IP`）。
- **k3s 部署架构（`deploy/k8s/`）**：
  - 命名空间 `risk-rag`，`30-app.yaml` 采用 `Recreate` 策略匹配单写者 Milvus Lite PVC（`riskagent-data-pvc`, `2Gi`）。
  - `initContainer`（`bootstrap-milvus-index`）校验 `/app/.milvus/index_manifest.json` 指纹 `dfa5bb83e2671c5b47b9f0c3b766b32e7fbadbb0`，缺失时从 GitHub Release 下载 `milvus-bailian.tar.gz` 并校验 SHA256。
  - 配合 `20-redis.yaml` 提供响应缓存，`40-ingress.yaml` 通过 Traefik 中间件处理 `/rag` 到 `/` 的前缀剥离与重定向；`01-configmap.yaml` 配置 `RISKAGENT_MAX_PER_SOURCE="3"`、`RISKAGENT_MAX_PER_SECTION="2"`、`RISKAGENT_SKIP_FANOUT_FOR_MODERATE="false"`、`RISKAGENT_FAST_SYNTHESIS_FOR_NON_COMPLEX="true"` 与 `RISKAGENT_USE_LLM_CHUNKING="false"`。

## 受限原文引用

`rag.reviewed_sources` 为已复核的 PDF 片段提供独立读取入口。服务从可信发布作业接收 `Release`，固定来源、发布者、版本、文件 SHA-256 和复核编号。读取时使用已认证的服务身份，核对当前授权和每段原文。字符范围使用原页文本，保留原始空白。切片 ID 包含版本、物理页和字符区间。

`exact_reviewed_answer` 只处理单一片段可确定回答的问题，沿用数字证据门禁，发送前再次解析当前版本。撤回、修订、恢复产生新版本，旧引用均需重新获取。无法确定时返回 `None`，不回退到旧索引。此入口不负责选择权威来源或审核修订稿，尚未切换默认检索链路。

## RiskData 的单文档查询

`rag.release_index` 通过可信消费作业把带原坐标的行、BM25 倒排项和归一化向量共同提交。查询时限定已授权的来源，融合关键词排序和精确余弦排序，返回时重新检查读权限与版本。重新发布文档只更新对应索引。此路径适用于指定规则或小文档，精确向量扫描成本随文档长度线性增长。现有大库的 Milvus 路径保持独立。离线哈希向量只能用于验证集成行为。
