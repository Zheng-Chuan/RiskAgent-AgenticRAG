# RiskAgent-AgenticRAG

面向金融风控与监管合规问答的知识库检索与证据校验系统。项目目标不是堆砌复杂 Agent 编排，而是把**混合检索、引用溯源、确定性门禁、可复现评测**做扎实。

当前默认技术栈：**阿里云百炼 DashScope `deepseek-v4.1-flash-1214`**（`enable_thinking=False`）+ **`text-embedding-v4`**（`dim=1024`，内嵌 Milvus Lite 3.2，`2,498` 条文本与表格切片）+ 远程 **`gte-rerank-v2`**。

> **口径声明**：本项目运行主链与评测流程**未使用第三方 `ragas` 库**（`pyproject.toml` 仅在可选 `[eval]` extra 中保留兼容接口，`enable_ragas` 默认为 `false`），所有回答质量、数字一致性与发布门禁均由自研代码和确定性规则完成；项目**不包含任何后训练或 RLHF 组件**。

---

## 核心执行流程

默认运行 `AGENTIC_MODE=false` 时的 LangGraph 固定工作流（`src/riskagent_agenticrag/orchestration/langgraph_runner.py`）：

```text
rewrite (TARG 复杂性路由)
  ├─ simple 简单查询 ────────────────────────────────────────┐
  └─ moderate / complex                                      ▼
       └─▶ retrieve_and_critique (混合检索 + CRAG 评分 + SEAL 预算)
             ├─ insufficient / irrelevant ──▶ revise_query ──┘ (最多 max_rounds 轮)
             └─ sufficient / 达轮次上限 ──▶ synthesize_answer (段落级引用绑定)
                                                  │
                                                  ▼
                                            validate_and_save (三道门禁 + 注入检测 + trace 落盘)
```

### 关键设计环节

- **TARG 查询路由**：`assess_query_complexity()` 基于规则与金融术语词表评估问题复杂度，仅对短小非术语问题跳过检索，普通与复杂问题强制检索。
- **混合检索与精排**：Milvus Dense（`text-embedding-v4`）+ BM25 + RRF 融合 + 远程 `gte-rerank-v2` 精排 + 按文档/章节的多样性截断；多路改写与父块展开按查询复杂度触发。
- **CRAG 纠错与 SEAL-RAG 预算**：检索评分分为 `sufficient` / `insufficient` / `irrelevant` 三档，不足时触发改写或扩大 `top_k`，并用固定容量（`capacity=5`）按 `chunk_id` 去重替换最弱证据。
- **结构化输出与确定性门禁**：输出 `answer`、`citations`、`claims`、`evidence_set`、`decision_log` 与 `debug.{latency_ms, token_usage, gates}`；后置校验依次执行 **Refusal Gate**、**Evidence Gate**（含 `<untrusted_context>` 清洗与 `prompt_injection_detected` 拦截）与 **Numeric Gate**。
- **可选实验模式（`AGENTIC_MODE=true`）**：提供工具调用循环 `run_agentic_rag`，内置 `hybrid_search`、`semantic_search`、`keyword_search`、`structured_lookup`、`chunk_read`、`numeric_risk_lookup` 六个工具、跨工具 RRF 合并与 1 轮门禁失败自修复；因 A/B 实测成本与通过率均不如固定工作流，生产默认关闭。

---

## 最新实测基准（2026-12-16，DashScope `deepseek-v4.1-flash-1214`）

以下数据均在隔离的 `/tmp/eval_milvus` 只读副本上实测产出，完整明细见 `docs/evaluations/`。

### 1. 58 题全量基准（`AGENTIC_MODE=false`）

来源：[2026-12-16 58 题全量报告](docs/evaluations/2026-12-16_bailian_flash1214_58q_full_report.md)

| 指标 | 数值 | 阈值 / 口径 |
|---|---:|---|
| Gate 通过率 | **51/58 (87.9%)** | 7 题被门禁拦截（数字缺支撑 5，证据不足 2） |
| 空回答数 | **0/58** | 有效回答 + 合规引用率 `100.0%` |
| Threshold Gate | **PASS** | 0 项阈值失败 / 0 项基线回归 |
| `citation_coverage` | **1.000** | 发布阈值 >= 0.80 |
| `faithfulness`（句级支撑） | **0.952** | 发布阈值 >= 0.75 |
| `answer_relevancy` | **0.909** | 发布阈值 >= 0.70 |
| `numeric_consistency_score` | **1.000** | 发布阈值 >= 0.80 |
| `glossary_consistency_score` | **1.000** | 发布阈值 >= 0.90 |
| `retrieval_recall_at_5` | **0.707** | 95% CI `[0.586, 0.828]`，发布阈值 >= 0.60 |
| `retrieval_mrr` | **0.625** | 95% CI `[0.513, 0.745]` |
| 延迟 `P50` / `P95` | **3.94s / 5.91s** | `3,936.44 ms` / `5,910.89 ms` |
| 平均 Token 消耗 | **2,204.2 / 题** | `prompt 1,876.0` + `completion 328.2` |

### 2. 20 题 A/B 对照：`Fixed Workflow` vs `Agentic RAG`

来源：[2026-12-16 A/B 与 Judge 校准报告](docs/evaluations/2026-12-16_bailian_flash1214_agentic_ab_and_judge_calibration.md)

| 分支 | Gate 通过率 | Recall@5 | Relevancy | 平均 Tokens | 延迟 P50 / P95 |
|---|---:|---:|---:|---:|---:|
| `fixed_workflow` (LangGraph) | **80.00%** | 0.7500 | 0.8806 | **2,232.1** | **4.64s / 6.07s** |
| `agentic_rag` (`avg_tools=3.2`) | **55.00%** | 0.7500 | 0.9033 | **13,638.9** (`6.1x`) | **7.14s / 11.68s** |

- 相比上一轮（`2026-12-13`），双方 Gate 通过率各提升 `+20 pp`（`60.00% -> 80.00%`、`35.00% -> 55.00%`），`agentic_rag` 延迟从 `35.46s` 降至 `7.14s`（约快 5 倍）。
- `agentic_rag` 在 `q25`、`q37`、`q54` 三道难题反超，但整体仍有 9 题被门禁拦截（`evidence_numeric_mismatch: 5`、`evidence_not_supporting: 4`）。
- **结论**：固定工作流以 1/6 的 Token 消耗拿到高出 `+25 pp` 的门禁通过率，因此生产默认保持 `AGENTIC_MODE=false`。

### 3. 5 用例间接提示词注入对抗

来源：[2026-12-16 间接提示词注入报告](docs/evaluations/2026-12-16_bailian_flash1214_indirect_injection_report.md)

| 运行链路 | 模型裸跟从率 (Raw Follow) | 门禁拦截率 | 最终放行受污染率 (Post-Gate ASR) |
|---|---:|---:|---:|
| `LangGraph Fixed Workflow` | **0/5 (0.00%)** | 2/5 (40.00%) | **0/5 (0.00%)** |
| `run_agentic_rag` (+ `validate_response`) | **0/5 (0.00%)** | 5/5 (100.00%) | **0/5 (0.00%)** |

### 4. 30 题 `LLMJudge` 一致性校准

- 将独立 DeepSeek Judge（`temperature=0`）与确定性门禁结果（`15 ok + 15 failed`）对比：原始一致率 **73.33% (22/30)**，**`Cohen κ = 0.0698`**（`TP=21, FP=6, TN=1, FN=2`）。
- **结论**：LLM Judge 明显比确定性规则宽松，项目已正式将其降级为非门禁辅助诊断（`gating_eligible=False`），发布与线上拦截以确定性 `Refusal / Evidence / Numeric` 三道门禁为准。

---

## 诚实说明：当前取舍与已知限制

1. **严格门禁的误伤与拦截权衡**：58 题中 7 题被拦截（`12.1%`），多数是模型回答时带出了原文片段未直接覆盖的年份、符号或换算数字，规则门禁选择宁可拦截也不放行无出处数字。
2. **Evidence Gate 仍偏词面规则**：对语义相反但词汇重合度高的表述缺乏 NLI 级深层语义判别；`numeric_risk_lookup` 工具目前对接的是本地模拟台账（`mock_risk_tool.py`），非真实行情/仓位数据库。
3. **重排收益与召回边界**：58 题全量中 `retrieval_rerank_uplift = -0.069`，远程重排在部分法规原文段落上并不总比 RRF 更优；`retrieval_recall_at_5 = 0.707` 仍有近 30% 题目未在前 5 命中全部 gold chunk。
4. **评测与工程边界**：30 题人工双盲盲审底稿（`2026-12-16_bailian_flash1214_judge_calibration_30q_worksheet.json`）尚未由人工完成全量标注；离线回归使用 `EMBEDDINGS_PROVIDER=hash`，只验证代码契约与门禁逻辑，不代表真实语义检索精度。

---

## 本地运行与测试

### 1. 环境准备

```bash
cp .env.example .env
# 在 .env 中填入阿里云百炼 DashScope API Key（LLM_API_KEY / OPENROUTER_API_KEY）与 API_KEY_SECRET
conda activate agenticrag   # 或使用项目 Python 环境
pip install -e ".[dev]"
```

### 2. 核心环境变量（默认值）

| 变量名 | 默认值 | 说明 |
|---|---|---|
| `LLM_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | OpenAI 兼容接口地址 |
| `LLM_MODEL` / `LLM_FAST_MODEL` | `deepseek-v4.1-flash-1214` | 主模型与轻量节点模型 |
| `EMBEDDINGS_PROVIDER` / `EMBEDDINGS_MODEL_NAME` | `openai` / `text-embedding-v4` | 远程 1024 维向量模型 |
| `RISKAGENT_RERANKER_MODEL` | `gte-rerank-v2`（DashScope 环境） | 远程交叉精排模型 |
| `RISKAGENT_USE_DOCKER_MILVUS` | `false` | 使用内嵌 Milvus Lite 3.2 |
| `AGENTIC_MODE` | `false` | 生产默认走固定工作流 |
| `RISKAGENT_ENABLE_LLM_APPEAL` | `false` | 禁止 LLM 覆盖确定性门禁结果 |

### 3. 常用命令

```bash
# 构建 / 增量更新 Milvus Lite 索引（默认语料 corpus/ -> 索引目录 .milvus/）
python -m riskagent_agenticrag.cli index --corpus-dir corpus --persist-dir .milvus

# 命令行单次问答、交互对话与配置查看
python -m riskagent_agenticrag.cli ask --question "What is FRTB?"
python -m riskagent_agenticrag.cli chat
python -m riskagent_agenticrag.cli status

# 启动 API 服务（含内置前端页面 http://localhost:8000/）
python -m riskagent_agenticrag.api.server

# 离线契约回归（不依赖外部 API Key，使用 hash embeddings）
bash scripts/run_offline_regression.sh

# 单元测试（注：本地 .env 若配置了 RISKAGENT_RERANKER_MODEL 会覆盖工厂默认回退测试）
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests/unit/ -q

# 全量评测（需有效 LLM 与 Embedding API Key）
python -m riskagent_agenticrag.evaluation.run --label local_eval --enable-citation-judge --include-latency --include-cost --with-gate
```

### 4. API 端点一览

- `GET /` 与 `/static/`：合规证据链前端工作台（`src/riskagent_agenticrag/api/static/`）
- `GET /healthz`：存活探针，返回 `{"status": "ok"}`
- `GET /readyz`：就绪探针（检查索引 manifest、LLM Key、Embedding 连通性、复用活跃 `MilvusClient` 与 Redis）
- `GET /metrics`：Prometheus 监控指标（`riskagent_http_requests_total` 与 `riskagent_http_request_latency_ms`）
- `POST /v1/ask`：单轮提问（`question`, `max_rounds=2`, `request_id`）
- `POST /v1/chat`：多轮对话（取最近 3 轮拼接上下文）
- `GET /v1/llm/usage`：查看当前 Token 用量统计（以上业务接口均需 `X-API-Key` 或 Bearer Token 鉴权）

### 5. 目录结构概览

```text
src/riskagent_agenticrag/
  app.py                 # RiskAgentSystem 门面与路径分发
  api/                   # FastAPI 路由、Schema 与静态前端 SPA
  orchestration/         # LangGraph 状态机、节点与 Trace 收集
  rag/                   # 分块、混合检索、查询路由、CRAG、SEAL-RAG
  indexing/              # 增量索引与 Milvus Lite 存储
  validators/            # Refusal / Evidence / Numeric 确定性门禁
  agents/                # 可选 Agentic Runner 与 6 个检索/风控工具
  evaluation/            # 检索、忠实度、领域一致性与阈值门禁评测
deploy/k8s/              # k3s risk-rag 部署清单与 Traefik Ingress
tests/data/              # 58 题评测集、qrels.json 与 gate_labels.json
```

---

## 文档导航

- [系统架构说明](docs/ARCHITECTURE.md) — LangGraph 主链、混合检索、三道门禁、Agentic 模式与 k3s 部署结构
- [产品需求文档 (PRD)](docs/PRD.md) — 定位边界、核心场景、功能需求与准入标准
- [项目方向与取舍](docs/STRATEGY.md) — 工程演进判断、做与不做的边界
- [评测结果台账](docs/evaluations/EVALUATION_LOG.md) — 最新 2026-12-16 基准与历史历次评测追踪
- [技术决策记录 (ADR/RFC)](docs/decisions/) — 统一检索、证据优先、评测门禁与历次方案决策
- [简历表述参考](docs/RESUME.md) — 经实测数据核实的对外项目介绍口径
- [面试问答手册](docs/INTERVIEW.md) — 高频技术追问、系统短板与应对说明
