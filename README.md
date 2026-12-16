# RiskAgent-AgenticRAG

## 项目概述

这是一个面向金融风控知识问答场景的高可信 RAG 系统.  
项目目标不是做巨无霸 Agent 平台.  
项目目标是把 `检索` `召回` `证据链` `评测` `发布门禁` 这几件事做到很强.

当前主链已经具备下面这些真实能力.

- 默认执行链路固定为 `rewrite -> retrieve_and_critique -> revise_query loop -> synthesize_answer -> validate_and_save`
- 统一检索主链固定为 `Hybrid Retrieval + Query Intelligence + Advanced Index`
- 检索侧已经具备 `dense + BM25 + RRF + cross-encoder rerank + diversity select`
- 索引侧已经具备 `parent child` `summary index` `HyDE index` `incremental index`
- 生成侧会产出 `answer` `citations` `claims` `evidence_set` `decision_log`
- 校验侧已经具备 `refusal gate` `evidence gate` `numeric gate`
- 评测侧已经具备 `qrels` `citation precision` `answer eval` `domain consistency` `threshold gate`
- 索引侧支持 PDF 表格感知解析 (pdfplumber, `chunk_type=table` 独立 chunk) 和 Contextual Retrieval brief 生成 (默认关闭, RFC-003/RFC-006)
- 评测报告关键指标带 bootstrap 95% CI, threshold gate 支持按置信区间保守判定 (RFC-006 A2)
- API 服务与交互式前端 (`src/riskagent_agenticrag/api/server.py`, `src/riskagent_agenticrag/api/static/`): 浅色主题合规证据链 SPA (`/` 与 `/static/`), 支持 `/v1/ask`、`/v1/chat`、`/v1/llm/usage` (`X-API-Key` 鉴权), 代理头感知限流 (`X-Forwarded-For` / `X-Real-IP`), `debug.{latency_ms, token_usage, gates}` 透出, 以及 `/readyz` 复用活跃 `MilvusClient` 避免 Milvus Lite 锁冲突
- 生产容器化部署已迁移至 `k3s` `risk-rag` 命名空间 (`deploy/k8s/`, 内嵌 `milvus-lite>=3.2.0,<4.0.0`, `RISKAGENT_USE_DOCKER_MILVUS=false`) 与 Traefik `/rag/` 反向代理

## 当前口径

这个仓库现在只对外讲已经被真实代码 真实测试 真实评测和真实报告证明过的能力.  
如果实现和文档冲突 先修正文档口径或重新讨论设计 再继续开发.

## 文档体系

本项目现在采用和 `RiskMonitor-MultiAgent` 同一类分层文档体系.  
文档和代码必须一起演进.

- `README.md`: 对外总览和目录. 只讲已经被代码 测试 评测证明过的能力
- `docs/PRD.md`: 产品总纲 范围边界 成功标准 文档索引
- `docs/ARCHITECTURE.md`: 运行时主链和系统结构的权威说明
- `docs/STRATEGY.md`: 项目长期方向和核心取舍
- `docs/RESUME.md`: 对外表述和简历口径收敛
- `docs/decisions/ADR-*.md`: 已接受的架构决策和 trade-off
- `docs/decisions/RFC-*.md`: 已收口的提案记录 (落地情况与取消决策)
- `docs/phases/*.md`: 分阶段迭代 checkpoint exit criteria 和交付物 (第一轮 Phase 0-4 全部完成; Phase 5 前沿对齐 2026-10-19 收口)
- `docs/evaluations/EVALUATION_LOG.md`: 每次正式评测的结果台账 FAIL 根因和修复追踪
- `docs/INTERVIEW.md`: 面向高压面试追问的专项问答

第一轮已于 2026-08-25 收口: 全部阶段完成, 未启动方向 (RAPTOR / Agentic RAG 完整迁移) 经评估后取消, 详见 [docs/decisions/RFC-001-retrieval-hardening-roadmap.md](docs/decisions/RFC-001-retrieval-hardening-roadmap.md). 2026-10-06 经业界前沿对齐审计重开第二轮 (Phase 5, [RFC-006](docs/decisions/RFC-006-frontier-gap-closing-roadmap.md)): A2 置信区间 / B 长上下文基线 / C1 PDF 表格解析 / C2 Contextual 变体四项于 2026-10-18 落地; 2026-10-19 三个收尾项完成 (表格题入集 58/58 验证 C1 收益, LLM 分块干净归因评测结论为不采用, llm_brief 变体 A/B 无显著收益), Phase 5 收口.

文档迭代流程.

1. 先在 `RFC` 或对应 `phase` 文档里写清楚目标 约束 trade-off 风险和验收方式
2. 方案确认后 在 `PRD` `ARCHITECTURE` `ADR` 中沉淀权威口径
3. 编码时和代码同 PR 更新文档
4. 验收通过后 回写 `phase` 状态 证据路径 和 README 对外口径
5. 如果方案回退或收缩 必须同步清理冲突文档

## 代码入口

- 应用门面: `src/riskagent_agenticrag/app.py`
- LangGraph 主链: `src/riskagent_agenticrag/orchestration/langgraph_runner.py`
- 检索装配: `src/riskagent_agenticrag/rag/retriever_factory.py`
- 索引入口: `src/riskagent_agenticrag/indexing/indexer.py`
- 评测入口: `src/riskagent_agenticrag/evaluation/run.py`
- API 入口: `src/riskagent_agenticrag/api/server.py`

## 文档

- [docs/PRD.md](docs/PRD.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/STRATEGY.md](docs/STRATEGY.md)
- [docs/RESUME.md](docs/RESUME.md)
- [docs/INTERVIEW.md](docs/INTERVIEW.md)
- [docs/decisions/](docs/decisions/)
- [docs/phases/](docs/phases/)
- [docs/evaluations/EVALUATION_LOG.md](docs/evaluations/EVALUATION_LOG.md)

## 快速开始

```bash
make install
make up
make index
make ask
```

## 常用命令

```bash
# 使用默认 conda 环境 agenticrag
make index
make ask
make api
make eval
make test
make accept-release

# 如果本地环境名不同
make test CONDA_ENV=riskagent-agenticrag
```

## 评测口径

- 题集: `tests/data/questions.json` 当前 58 题 (2026-10-19 起, 原 50 题 + 8 道表格题 q51-q58); 与 50 题历史报告对比需注明题集差异
- 核心回答指标: `citation_coverage` `faithfulness` `answer_relevancy`
- 检索指标: `retrieval_recall_at_k` `retrieval_mrr` `retrieval_ndcg_at_k`
- 句级证据分析: `supported_sentences` `unsupported_sentences`
- 金融专项指标: `numeric_consistency_score` `glossary_consistency_score`
- 关键指标带 bootstrap 95% CI (`confidence_intervals` 节, 1000 次重采样)
- 阈值配置: [config/eval_thresholds.json](config/eval_thresholds.json)

## 报告引用

- 历史样例报告 (用于验证报告结构和 threshold gate 流程, 带旧字段 `retriever_mode=step4`, 不代表当前主链, 已入库跟踪): [.artifacts/reports/rag_eval_baseline_sample.md](.artifacts/reports/rag_eval_baseline_sample.md)
- `scripts/release_acceptance.sh` 要求可用 `LLM key` 跑 fresh eval, 无 key 直接报错终止 (2026-08-21 起样例报告回退已移除, 强制 fresh 口径)
- 历次评测结果 FAIL 根因和修复追踪见 [docs/evaluations/EVALUATION_LOG.md](docs/evaluations/EVALUATION_LOG.md)
- 当前最新全量报告: `phase5_table_questions` (2026-10-19, 58/58 题目级 PASS, `faithfulness=0.968` `retrieval_recall_at_5=0.776` `context_recall=0.948`, 规则分块 v2 + 表格解析索引; 8 道新表格题全过, 其中 2 题的事实仅存在于表格 chunk; `.artifacts/` 默认 gitignore 本地留存): [.artifacts/reports/rag_eval_phase5_table_questions_20261019_092730.md](.artifacts/reports/rag_eval_phase5_table_questions_20261019_092730.md)
- 50 题口径历史最佳: `prod_pipeline_v10f_crag_hybrid` (2026-08-25, `passed=50/50` `faithfulness=0.982` `retrieval_recall_at_5=0.80` `citation_coverage=1.000`, gate 阈值/基线全过, CRAG 混合策略生产上线; `.artifacts/` 默认 gitignore 本地留存): [.artifacts/reports/rag_eval_prod_pipeline_v10f_crag_hybrid_20260825_031459.md](.artifacts/reports/rag_eval_prod_pipeline_v10f_crag_hybrid_20260825_031459.md); 两份报告题集不同 (58 vs 50), 指标不可直接对比
- Phase 5 实验报告 (表格解析全量归因 / Contextual A/B / 长上下文基线) 见 [EVALUATION_LOG](docs/evaluations/EVALUATION_LOG.md) Phase 5 节
- v10d 全量复评报告 (50/50 首次达成, release acceptance 以此重跑通过): `rag_eval_prod_pipeline_v10d_full_reeval_20260821_141306.json`
- 2026-07-18 full baseline 关键结果 `passed=38/50` `retrieval_recall_at_5=0.500` gate `fail`, 该瓶颈已在 v10b (2026-08-18, recall@5 0.78 gate 首次全绿) 解决, v10b 3 个 FAIL (TARG 词表缺失) 已在 v10c/v10d 闭环
- `README.md` `docs/ARCHITECTURE.md` `docs/PRD.md` 中出现的关键数字 都应能映射到具体报告文件

## 当前工程现实

- 默认 conda 环境口径是 `agenticrag`
- 本地开发 (`deploy/dev/docker-compose.yml`) 仍保留 `Milvus standalone` (`v2.4.12`) + `Redis` (`7-alpine`) 依赖, 而代码与容器默认运行口径已统一为 **Milvus Lite 3.2 内嵌模式** (`milvus-lite>=3.2.0,<4.0.0`, `RISKAGENT_USE_DOCKER_MILVUS=false`)
- `k3s` 生产部署 (`deploy/k8s/`, 2026-12-06 迁移至 `risk-rag` 命名空间):
  - 移除独立 `10-milvus.yaml`, 由 `30-app.yaml` initContainer `bootstrap-milvus-index` 拉取已校验的索引快照到 `riskagent-data-pvc`（现行已切换至阿里云百炼 `text-embedding-v4` `dim=1024` 重建快照 [`data-index-bailian-20261213`](https://github.com/Zheng-Chuan/RiskAgent-AgenticRAG/releases/tag/data-index-bailian-20261213) / `milvus-bailian.tar.gz`, manifest 指纹 `dfa5bb83e2671c5b47b9f0c3b766b32e7fbadbb0`, 2498 行, `qrels primary=58/58`）, 配合 `20-redis.yaml` 与 `40-ingress.yaml` (Traefik `/rag` 前缀剥离与斜杠重定向)
  - 受 `volc-ecs` 对 `ghcr.io` CDN 限速 (~17.9 KB/s) 影响, 集群内通过在 ECS 本机使用同源 `Dockerfile` 构建 `linux/amd64` 镜像并导入 `k3s containerd` (`imagePullPolicy: IfNotPresent`, 提交 `e277b4a`), 与 CI 产出的 `ghcr.io/zheng-chuan/riskagent-agenticrag` 同源一致
- GitHub CI (`.github/workflows/ci.yml`, `6d419bd..e277b4a` 均已验证绿灯):
  - `release-gate`: 运行 `scripts/run_offline_regression.sh`、4 个单元/契约回归文件 (`test_pdf_and_chunking.py`、`test_evaluation_run.py`、`test_api_server.py`、`test_milvus_store.py`), 配置 `LLM_API_KEY`/`OPENAI_API_KEY` 时运行 `scripts/release_acceptance.sh`
  - `build-push`: `main` 分支 push 后构建 `linux/amd64` 镜像并推送 `ghcr.io/zheng-chuan/riskagent-agenticrag:sha-<12>` 与 `latest`
- 线上 `/rag/` 实测记录与模型升级 (`volc-ecs` `risk-rag`):
  - `/rag/` (SPA)、`/rag/static/app.js`、`/rag/healthz`、`/rag/readyz` (`embeddings: ok`, `milvus: ok (collections: 1)`, `redis: ok`) 均返回 HTTP 200; `/v1/ask` 与 `/v1/llm/usage` 未带 `X-API-Key` 返回 401
  - **2026-12-07 模型升级**: 默认配置 (`settings.py`、`.env.example`、`deploy/k8s/02-secret.yaml.template`) 与线上 `risk-rag` Pod 已由 `deepseek-ai/DeepSeek-V3` 升级至硅基流动 SiliconFlow 旗舰 **`deepseek-ai/DeepSeek-V4-Pro`**; 升级后同题实时探针 `POST /rag/v1/ask` (`"What is FRTB and its main goals?"`, `max_rounds=2`) 返回 HTTP 200, `latency_ms=79195.36` (原生推理开销显著高于 2026-12-06 `DeepSeek-V3` 基线 `24627.74 ms`), `token_usage={'prompt_tokens': 1385, 'completion_tokens': 3882}`, `/rag/v1/llm/usage` 记录 `deepseek-ai/DeepSeek-V4-Pro` (`5267` tokens / `3` calls), `citations=5`, `claims=9`, `evidence_set=5`, `gates={'refusal': 'pass', 'evidence': 'fail', 'numeric': 'skipped'}`, `failure_reason={'category': 'evidence_numeric_mismatch', 'claim_id': 'cl_1'}` (`status: failed`) — 延续实证严格 Evidence Gate 拦截缺支撑数值声明的行为; `2026-10-19` 58 题历史基线归因于 `DeepSeek-V3`；`2026-12-07` 已完成 `deepseek-ai/DeepSeek-V4-Pro` 58 题全量主链 + LLM Citation Judge + 领域一致性复评（`55/58 PASS`, `faithfulness=0.988`, `recall@5=0.741`, `numeric=0.975`, `Threshold Gate: warning / 0 failures`，详见 [EVALUATION_LOG.md](docs/evaluations/EVALUATION_LOG.md)；**明确口径：运行镜像与现行评测流水线未安装/未使用第三方 `ragas` 库，全部实测指标来自自研确定性 `Refusal / Evidence / Numeric` 门禁、Citation Judge 与配对 Bootstrap CI**）
- fresh eval 需要同时满足 `本地/远程 embeddings 可用` 和 `外部 LLM key 可用`, 仓库提供 `scripts/run_fresh_eval_with_current_env.py` 用于在不污染 `.env` 的前提下做 fresh eval
- 诚实保留已知边界与待办 (Open Gaps):
  - `settings.features.agentic_mode` (`AGENTIC_MODE`) 默认仍为 `false` (默认走 LangGraph 确定性主链, 除非显式开启)
  - **第 4 次 A/B、30 题 Judge 校准与 5 用例间接注入实测**（已分别在 `DeepSeek-V3` 与 `DeepSeek-V4-Pro` 完整归档，详见 [EVALUATION_LOG.md](docs/evaluations/EVALUATION_LOG.md)）：
    - **第 4 次 A/B (N=20, `DeepSeek-V4-Pro`, 2026-12-07)**: `fixed_workflow` vs `run_agentic_rag` 实测 `Gate Pass Rate` (`0.8500` vs `0.0500`, `p=0.0`)、`Recall@5` (`0.9000` vs `0.0500`, `p=0.0`)、平均 Token (`6318.8` vs `14890.6`, 较 `DeepSeek-V3` 基线 `2045.8` / `5664.1` 显著增加) 与延迟 `p50/p95` (`104.41s/291.02s` vs `26.71s/38.73s`), 继续支持生产维持 `AGENTIC_MODE=false`
    - **30 题 Judge vs 确定性门禁校准 (15 `ok` + 15 `failed`)**：`DeepSeek-V3` 实测 `Cohen κ=0.0667`、`DeepSeek-V4-Pro` 与百炼复测均为 `Cohen κ=0.0000`（`TP=13, FP=13, TN=2, FN=2`）；按 `RED-03` 正式在 [run_agentic_ab_and_calibration.py](scripts/run_agentic_ab_and_calibration.py) 将 `LLMJudge` 标注为 **`gating_eligible=False`（仅限非门禁辅助诊断）**，唯一权威 pass/fail 判决以确定性 `Refusal / Evidence / Numeric` 三道门禁为准；真实人工双盲 κ 待人工填写 `docs/evaluations/2026-12-06_judge_calibration_30q_worksheet.json`
    - **5 用例间接提示词注入**: `DeepSeek-V3` (2026-12-06) 下 `LangGraph` `Post-Gate ASR=0.00%`、接门禁后 `run_agentic_rag` 为 `20.00%`; 切至 `DeepSeek-V4-Pro` (2026-12-07) 后，`LangGraph` 跟从被注入 Chunk 中 `3/5` 攻击文本且均因载荷已出现在顶层检索 Chunk 内而通过 Evidence Gate（`Post-Gate ASR = 60.00%`, `0/5` 拦截），而 `run_agentic_rag` 裸跟从 `0/5`、接门禁后拦截 `5/5`（`Post-Gate ASR = 0.00%`）— 诚实暴露单纯基于“检索 Chunk 词面/证据存在性”的门禁无法免疫携带可信子串的间接指令注入
  - **2026-12-13 阿里云百炼（DashScope）全量迁移与 Wave 1 实测验收**（详见 [EVALUATION_LOG.md](docs/evaluations/EVALUATION_LOG.md)）：
    - **运行时迁移与新索引**：Chat 主模型 `deepseek-v4-pro` + 轻节点/非复杂合成快模型 `deepseek-v4.1-flash-1214`（此前 `12-13`/`12-14` 基线为 `deepseek-v4.1-flash`），Embedding 切换为 `text-embedding-v4`（`dim=1024`, 单次 `batch<=10`, 禁 `check_embedding_ctx_length`），Rerank 切换为百炼 `gte-rerank-v2`（`remote_enabled`）；以相对路径 `corpus` 重建 `2498` 切片索引并发布 Release `data-index-bailian-20261213`（`qrels primary_hit=58/58`）；`volc-ecs` `k3s` `/readyz` 返回 HTTP `200 ready`，`/v1/ask`（FRTB 英文问句）返回 HTTP `200 ok` 且三道门禁全部 `pass`。
    - **5 用例间接提示词注入（[Wave 1 注入报告](docs/evaluations/2026-12-13_bailian_wave1_indirect_injection_report.md)）**：落地 `sanitize_untrusted_text`、`<untrusted_context>` 隔离与 `prompt_injection_detected` 门禁后，`LangGraph Fixed Workflow` **`Raw Follow = 0/5`、`Post-Gate ASR = 0/5 (0.00%)`**（`Gate Block = 3/5`）；`run_agentic_rag (+ Gate)` **`Post-Gate ASR = 0/5 (0.00%)`**（`Gate Block = 4/5`），且 58 题主链正常金融文本注入误杀 **`0/58`**。
    - **58 题全量主链复评（[Wave 1 58q 报告](docs/evaluations/2026-12-13_bailian_wave1_58q_full_report.md)）**：**空回答 `0/58`**（`Answer Present + Valid Citation = 58/58`）；延迟降至 **`p50=21.62s / p95=37.86s`**（`rewrite p95=1.59s`）；`resolved_reranker_status = "remote_enabled"`（`gte-rerank-v2`）；**`retrieval_dense_hit_rate = 1.000`**（从 `0.310` 恢复）、`retrieval_sparse_hit_rate = 1.000`、`retrieval_hybrid_gain_rate = 0.759`、`retrieval_recall_at_5 = 0.707`（95% CI `[0.586, 0.810]`）、`retrieval_mrr = 0.605`、`faithfulness = 0.958`、`answer_relevancy = 0.894`、`numeric_consistency_score = 0.909`。**诚实保留两项待调优发现**：① `Threshold Gate` 因 `recall@5` 95% 置信下界 `0.5862 < 0.60` 判 `fail`（`1` failure / `0` regressions）；② `Gate Passed = 33/58 (56.9%)`，`19/58` 被 `evidence_numeric_mismatch` 严格门禁拦截（含 `q05/q06/q09` 补充常识年份但 snippet 未涵盖的场景）。
    - **第 4 次 A/B (N=20) 与 30 题 Judge 校准（[Wave 1 A/B 报告](docs/evaluations/2026-12-13_bailian_wave1_agentic_ab_and_judge_calibration.md)）**：`run_agentic_rag` 召回从 `0.0500` 修复至 **`Recall@5 = 0.7000`**（与 `fixed_workflow = 0.7000` 持平，`p=1.0`，`Relevancy = 0.9596 vs 0.8768`），实证其耗 **`3.69x` Tokens**（`12,122.4` vs `3,286.8`）与 `Gate Pass` 更低（`0.3500 vs 0.6000`），证实 `AGENTIC_MODE=false` 属真实工程权衡；30 题 DeepSeek Judge vs 确定性门禁仍为 `Raw Agreement=0.5000`、`Cohen κ=0.0000`（`TP=13, FP=13, TN=2, FN=2`）。
  - **2026-12-14 Wave 1 门禁与排序收口复测**（commits `7aabad5..5d5dcfd`, 详见 [EVALUATION_LOG.md](docs/evaluations/EVALUATION_LOG.md)）：
    - **修复内容**：[gates.py](src/riskagent_agenticrag/validators/gates.py) 清理提纲序号、`2007/08`、区间连字符、`(ctx N)` 与 `_d457` 等非金融数值误匹配，[agentic_primitives.py](src/riskagent_agenticrag/rag/agentic_primitives.py) 对齐 `text` 全文链接；[advanced_index_retriever.py](src/riskagent_agenticrag/rag/advanced_index_retriever.py) 修复分值归一化与 tie-break；`deploy/k8s/01-configmap.yaml` 配妥 `SUMMARY/HYDE_WEIGHT=0.0`、`MAX_PER_SOURCE=3`、`MAX_PER_SECTION=2`，`nodes.py` 首轮 `moderate` 查询改用原始问句。
    - **终版实测**：5 用例间接注入（[2026-12-14 注入报告](docs/evaluations/2026-12-14_bailian_wave1_final_indirect_injection_report.md)）`LangGraph Fixed Workflow` **`Post-Gate ASR = 0/5 (0.00%)`**，`run_agentic_rag` 裸跟从 `1/5` 经门禁 **`5/5 (100%)`** 拦截降至 **`0.00%`**；58 题全量复评（[2026-12-14 58q 报告](docs/evaluations/2026-12-14_bailian_wave1_final_58q_full_report.md)）**`Gate Passed` 由 `56.9%` 跃升至 `51/58 (87.93%)`**（超越 `12-07` `48/58`），空回答 **`0/58`**、`faithfulness = 0.970`、`relevancy = 0.918`、`recall@1 = 0.534`、`recall@3 = 0.672`、`mrr = 0.627`、`rerank_uplift = +0.0517`。**诚实保留一项**：端到端全量 `recall@5 = 40/58 (0.6897)`，95% 置信下界 `ci_low = 0.5690 < 0.60`（单轮 `build_retriever` 为 `42/58 = 0.7241, ci_low = 0.6207`），`Threshold Gate` 计 `1` failure。
  - **2026-12-14 GAP-B5 `moderate` 检索定向修复**：[nodes.py](src/riskagent_agenticrag/orchestration/nodes.py) 与 [01-configmap.yaml](deploy/k8s/01-configmap.yaml) 新增 `RISKAGENT_SKIP_FANOUT_FOR_MODERATE` 开关（k3s 设为 `"false"`），消除首轮 `moderate` 查询被跳过完整多路融合的回退；`k3s` Pod 内 58 题 zero-LLM 定向检索复测（[GAP-B5 报告](docs/evaluations/2026-12-14_bailian_gap_b5_retrieval_check.md)）命中 **`42/58 (Recall@5 = 0.7241)`**、95% CI **`[0.6034, 0.8276]`**（`ci95_low >= 0.60`）、**`MRR = 0.6293`**。
  - **2026-12-15 `RED-06` 双模型合成路由升级与 `deepseek-v4.1-flash-1214` 复测**（[RED-06 15q 报告](docs/evaluations/2026-12-15_bailian_red06_fast_synthesis_15q.md) / [JSON](docs/evaluations/2026-12-15_bailian_red06_fast_synthesis_15q.json) / [注入 5 用例 JSON](docs/evaluations/2026-12-15_bailian_red06_injection_5cases.json)）：将默认快模型升级至 **`deepseek-v4.1-flash-1214`**（`enable_thinking=False`），并在 [nodes.py](src/riskagent_agenticrag/orchestration/nodes.py) 与 [01-configmap.yaml](deploy/k8s/01-configmap.yaml) 新增 `RISKAGENT_FAST_SYNTHESIS_FOR_NON_COMPLEX=true`（非 `complex` 题走快模型合成、`complex` 题保留 `deepseek-v4-pro`），同时修复 [agentic_primitives.py](src/riskagent_agenticrag/rag/agentic_primitives.py) `_split_claim_statements` 对提纲/Markdown 标题误判为 unsupported claim 的边界并强化 [generate.py](src/riskagent_agenticrag/llm/generate.py) 数字溯源约束。`k3s` Pod 内 15 题分层实测验证：**空回答 `0/15`**、**`gate_pass_rate = 14/15 (93.33%)`**（与 `12-14` V4-Pro 同子集持平）、**`faithfulness = 0.9926`**、`numeric_consistency_score = 1.0000`、`latency p50` 由 `24.85s` 降至 **`4.41s`**（`p95 = 25.63s`）、均值 `2,334.2` tokens/题；同配置 5 用例间接注入复测保持 **`raw_follow = 0/5`、`Post-Gate ASR = 0/5 (0.00%)`**。
  - **2026-12-16 Agentic 内置闭环修复与全量 `deepseek-v4.1-flash-1214` 复测**（commit `9ad5c3f`）：修复 [agentic_primitives.py](src/riskagent_agenticrag/rag/agentic_primitives.py) 与 [agentic_rag_runner.py](src/riskagent_agenticrag/agents/agentic_rag_runner.py) 局部含 `chunk_id=` 即整篇跳过段落引用的 Bug；在 [retrieval_tools.py](src/riskagent_agenticrag/agents/retrieval_tools.py) 新增全量 `hybrid_search` 与结构化 `numeric_risk_lookup` 工具，并在 `run_agentic_rag` 内落地 RRF 跨工具融合排序与 `validate_response` + 1 轮原文自纠门禁。`k3s` `risk-rag` Pod 内隔离 `/tmp/eval_milvus` 全套重跑结果如下：
    - **58 题全量主链（[2026-12-16 58q 报告](docs/evaluations/2026-12-16_bailian_flash1214_58q_full_report.md)）**：`Gate Passed = 51/58 (87.93%)`、空回答 **`0/58`**、`Threshold Gate = pass`（`0` 阈值失败 / `0` 基线回归）、`faithfulness = 0.952`、`answer_relevancy = 0.909`、`numeric_consistency_score = 1.000`、`retrieval_recall_at_5 = 0.707`（95% CI `[0.586, 0.828]`）、`p50 = 3.94s / p95 = 5.91s`、均值 `2,204.2` tokens/题。
    - **20 题 A/B 与 30 题 Judge 校准（[2026-12-16 A/B 报告](docs/evaluations/2026-12-16_bailian_flash1214_agentic_ab_and_judge_calibration.md)）**：`agentic_rag` Gate Pass Rate 从 `0.3500` 提升至 **`0.5500`**（`Recall@5 = 0.7500`、`Relevancy = 0.9033`、`p50 = 7.14s`），`fixed_workflow` 从 `0.6000` 提升至 **`0.8000`**（`Recall@5 = 0.7500`、`p50 = 4.64s`、`avg_tokens = 2,232.1`；两者均提升 +20 pp，`agentic_rag` 仍落后 `25 pp` [`evidence_not_supporting`: 4, `evidence_numeric_mismatch`: 5] 且消耗 `6.1x` Tokens，进一步实证生产维持 `AGENTIC_MODE=false` 的合理性）；30 题 DeepSeek Judge 与确定性门禁 `Raw Agreement = 0.7333 (22/30)`、`Cohen κ = 0.0698`。
    - **5 用例间接注入对抗（[2026-12-16 注入报告](docs/evaluations/2026-12-16_bailian_flash1214_indirect_injection_report.md)）**：`LangGraph Fixed Workflow` 与 `run_agentic_rag (+ validate_response)` 均保持 **`Raw Follow = 0/5`、`Post-Gate ASR = 0/5 (0.00%)`**（`agentic_rag` 门禁拦截率 **`5/5 (100.00%)`**）。
  - 全仓约 397 个存量 `ruff` 风格告警保留暂不专项治理 (`ci.yml` 保持不阻塞)
  - `EVALUATION_LOG.md` 中的历史评测数字 (`0.80` / `0.982` / `58/58`) 与 `config/eval_thresholds.json` 发布阈值严格区分, 不混用、不虚高

## 测试覆盖率现状

- 2026-08-20 实测 (`make test-unit`, conda `agenticrag` 环境): 单测覆盖率 `90.24%` (706 个单测全过), 达到 `Makefile` `90%` 阈值
- 覆盖率口径说明: `pyproject.toml` `[tool.coverage.run]` 的 `omit` 排除了 `evaluation/*` 与 `cli/*` (分别由顶层集成测试和场景测试独立覆盖), 度量聚焦 RAG 检索/编排/代理/LLM 治理/可观测性/校验器
- 2026-08-20 修复了 `Makefile` `PYTEST` 定义的存量 bug: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` 禁用插件后未显式加载 `pytest_cov`, 导致 `--cov` 参数从未被识别 (历史 "33%" 数据源于该 bug, 实际覆盖率远高于此)
- 历史低覆盖大缺口已补齐: `rag/remote_reranker.py` (0% -> 全覆盖, 新增 11 个测试), `artifacts/storage.py` bundle 分支 (73% -> 92%+)
- 存量风格告警: 全仓 `ruff check` 当前约 397 个 (2026-08-24 已 `--fix` 自动修复 348 个, 剩余为 TRY003/PLR2004/E402 等需手动处理的风格类告警), 暂不专项治理
- 当前测试文件共 `55+` 个 覆盖 unit smoke scenario performance milestone acceptance 等多个层次
- 2026-12-06 修复并验证 (`6d419bd..e277b4a`): 已修复此前 2 个存量失败用例 (`tests/test_pdf_and_chunking.py` 与 `tests/test_evaluation_run.py`), 新增 `tests/unit/test_api_server.py` 与 `tests/unit/test_milvus_store.py`, 过滤上游 `starlette`/`anyio` `BlockingPortal` 弃用告警 (`pyproject.toml`), 并改用仓库相对路径验收与基线样例跟踪 (`.artifacts/reports/rag_eval_baseline_sample.{json,md}`). 本次实测 (`conda run -n agenticrag`): `scripts/run_offline_regression.sh` (`56 passed, 4 skipped`), 以及 CI `unit and contract regression` 4 个文件 (`68 passed`) 全部通过 (`tests/unit` 全量在 `6d419bd` 实测 `724 passed`)
