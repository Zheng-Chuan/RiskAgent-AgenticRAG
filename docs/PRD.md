# RiskAgent-AgenticRAG PRD

## 1. 文档目标

本文档是 `RiskAgent-AgenticRAG` 的产品总纲.  
详细的战略 技术决策 分阶段规划和运行时主链分别沉淀在独立文档中.

- 产品战略与长期方向: [docs/STRATEGY.md](./STRATEGY.md)
- 技术决策记录: [docs/decisions/](./decisions/)
- 分阶段规划: [docs/phases/](./phases/)
- 评测结果台账: [docs/evaluations/EVALUATION_LOG.md](./evaluations/EVALUATION_LOG.md)
- 系统架构: [docs/ARCHITECTURE.md](./ARCHITECTURE.md)
- 对外表述: [docs/RESUME.md](./RESUME.md)

---

## 2. 项目定位

把 `RiskAgent-AgenticRAG` 做成一个非常强的高可信 RAG 项目.  
重点不在做巨无霸 Agent 平台.  
重点在把 `文档检索` `召回质量` `证据对齐` `评测可信度` `发布门禁` 做到顶级.

### 2.1 成功标准

- 主链固定为统一高可信 RAG 工作流 而不是不断切 mode
- 检索层必须在金融文档问答上稳定覆盖 `术语` `缩写` `条款` `数值条件` 这几类难点
- 每个回答都能回溯到 `citations` `claims` `evidence_set` 和 `decision_log`
- 评测必须把 `retrieval` `generation` `gate` 三层分开统计
- 任意一次结论都能追溯到 `数据集版本` `检索配置` `模型版本` `报告产物`

### 2.2 非目标

- 不做通用办公 Agent
- 不做重型多智能体协作平台
- 不做任务完成率导向的 workflow orchestration
- 不做无边界的工具调用扩张
- 不做和检索召回无关的功能堆砌

本项目只做一件事.  
把高可信文档问答里的检索和证据链做硬.

---

## 3. 核心用户与场景

### 3.1 核心用户

- 风控分析师
- Desk Risk Manager
- 监管与合规研究人员
- 金融知识库平台研发

### 3.2 核心场景

- 查询某监管条款或风险术语的定义与边界
- 比较两个规则口径 差异和适用条件
- 询问某个数值限制 是否 breach 以及证据来自哪里
- 对一份金融文档集合做高可信问答 并要求答案带引用
- 对一次回归改动判断 检索召回是否退化

---

## 4. 架构约束

系统始终保持 `高可信 RAG` 作为核心边界.  
可以有窄工具增强 但不能演化成无限扩张的 Agent 平台.

- 主链保持 `rewrite -> retrieve_and_critique -> revise_query loop -> synthesize_answer -> validate_and_save`
- 运行时统一走一条默认检索链 不再保留多套对外主模式
- 检索默认包含 `Hybrid Retrieval` `Query Intelligence` `Advanced Index`
- 输出必须包含结构化证据链
- 发布门禁必须以评测报告和阈值判断为准 不以主观演示为准

> 详见 [ADR-001](./decisions/ADR-001-unified-retrieval-pipeline.md)

---

## 5. 核心里程碑

| 阶段 | 目标 | 状态 | 详情 |
| :--- | :--- | :--- | :--- |
| Phase 0 | 对齐项目边界和文档口径 | ✓ 完成 | [phase-0-alignment.md](./phases/phase-0-alignment.md) |
| Phase 1 | 收敛统一高可信 RAG 主链 | ✓ 完成 | [phase-1-unified-rag-pipeline.md](./phases/phase-1-unified-rag-pipeline.md) |
| Phase 2 | 检索与召回强化 | ✓ 完成 | [phase-2-retrieval-hardening.md](./phases/phase-2-retrieval-hardening.md) |
| Phase 3 | 评测与门禁强化 | ✓ 完成 | [phase-3-evaluation-hardening.md](./phases/phase-3-evaluation-hardening.md) |
| Phase 4 | 发布与回归稳定化 | ✓ 完成 | [phase-4-release-readiness.md](./phases/phase-4-release-readiness.md) |
| Phase 5 | 前沿对齐 (置信区间 / 长上下文基线 / PDF 表格解析 / Contextual 变体) | 完成 (2026-10-19 收口, 含三个追加收尾项) | [phase-5-frontier-alignment.md](./phases/phase-5-frontier-alignment.md) |

(第一轮 2026-08-25 收口: 全部阶段完成, 未启动的方向已取消, 见 [RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md); 2026-10-06 经业界前沿对齐审计重开第二轮, 见 [RFC-006](./decisions/RFC-006-frontier-gap-closing-roadmap.md))

---

## 6. 关键技术决策

| 决策 | 状态 | 文档 |
| :--- | :--- | :--- |
| 统一默认检索主链 | Decided | [ADR-001](./decisions/ADR-001-unified-retrieval-pipeline.md) |
| 证据优先和后置 gate | Decided | [ADR-002](./decisions/ADR-002-evidence-first-validation.md) |
| 评测优先于演示口径 | Decided | [ADR-003](./decisions/ADR-003-evaluation-first-release-gate.md) |
| 下一阶段检索强化提案 | Closed (全部落地或取消) | [RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md) |
| 全链路可观测性 | Closed (P0/P1 已落地) | [RFC-002](./decisions/RFC-002-observability-full-chain-trace.md) |
| Contextual Retrieval | Implemented (默认关闭) | [RFC-003](./decisions/RFC-003-contextual-retrieval.md) |
| Agentic RAG 检索工具化 | Closed (阶段一已实现默认关闭, 迁移取消) | [RFC-004](./decisions/RFC-004-agentic-rag-paradigm.md) |
| 前沿差距收口路线图 (置信区间/长上下文基线/表格解析/Contextual 变体) | Implemented (2026-10-19 收口) | [RFC-006](./decisions/RFC-006-frontier-gap-closing-roadmap.md) |

---

## 7. 功能需求清单

| 编号 | 需求 | 关联阶段 |
| :--- | :--- | :--- |
| FR-1 | 系统必须支持统一检索主链和可控 revise loop | [Phase 1](./phases/phase-1-unified-rag-pipeline.md) |
| FR-2 | 系统必须支持 hybrid retrieval 与 rerank | [Phase 2](./phases/phase-2-retrieval-hardening.md) |
| FR-3 | 系统必须支持 query intelligence 和 advanced index | [Phase 2](./phases/phase-2-retrieval-hardening.md) |
| FR-4 | 系统必须支持 citations claims evidence_set decision_log | [Phase 1](./phases/phase-1-unified-rag-pipeline.md) |
| FR-5 | 系统必须支持 refusal evidence numeric 三类 gate | [Phase 3](./phases/phase-3-evaluation-hardening.md) |
| FR-6 | 系统必须支持 retrieval eval 与 answer eval 分离统计 | [Phase 3](./phases/phase-3-evaluation-hardening.md) |
| FR-7 | 系统必须支持离线回归和最小发布验收 | [Phase 4](./phases/phase-4-release-readiness.md) |
| FR-8 | 系统必须支持全链路 trace 可追踪可回放可诊断 | [RFC-002](./decisions/RFC-002-observability-full-chain-trace.md) |
| FR-9 | 系统必须支持 Contextual Retrieval 索引时上下文注入 | [RFC-003](./decisions/RFC-003-contextual-retrieval.md) |
| FR-10 | 系统必须支持 CRAG 三档纠错检索 (sufficient/insufficient/irrelevant) | [RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md) |
| FR-11 | 系统必须支持 TARG 自适应检索门控 (简单查询跳过检索) | [RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md) |
| FR-12 | 系统必须支持 SEAL-RAG 替换式检索 (固定 budget 避免膨胀) | [RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md) |

---

## 8. 非功能需求

- NFR-1: 检索结果必须可追溯到 source chunk 和 evidence
- NFR-2: 指标计算必须可复现
- NFR-3: 检索配置变化必须能反映到报告元信息
- NFR-4: 文档与代码口径必须同步
- NFR-5: 任何对外宣称的能力都必须能被测试或报告反查

---

## 9. 当前状态 (第一轮 2026-08-25 收口终态)

- qrels 已升级为 `chunk_id` 级 gold, recall 分母只计主 gold (relevance>=2), `qrels_gap_allowlist.json` 保持清空
- Self-RAG 已升级为 CRAG 三档评估, v10f 混合策略 (sufficient 门槛 0.7) 为生产默认
- 评测报告已落盘 `index_schema_version` `index_schema_fingerprint` `resolved_reranker_model` 等元信息, 可复现
- 发布门禁强制 fresh eval 口径: 无 `LLM key` 直接报错终止 (2026-08-21 起样例报告回退已移除)
- 50 题口径最佳报告 v10f: `50/50` PASS, `faithfulness=0.982` `retrieval_recall_at_5=0.80` `citation_coverage=1.000`, gate 阈值/基线全过, release acceptance 已以此重跑通过
- 文档口径已收口: 关键数字均可映射到具体报告文件

### 9.1 Phase 5 更新 (2026-10-19, 已收口)

- 题集 50 -> 58 题 (新增 q51-q58 表格题, qrels 指向 `chunk_type=table` gold); 最新 58 题全量报告 `phase5_table_questions` (58/58 题目级 PASS, faithfulness 0.968 / recall@5 0.776), 与 50 题历史报告不可直接对比
- RFC-006 四项 (A2 置信区间 / B 长上下文基线 / C1 表格解析 / C2 变体 A/B) 已于 2026-10-18 落地, 结论见 [phase-5](./phases/phase-5-frontier-alignment.md) 与 [EVALUATION_LOG](./evaluations/EVALUATION_LOG.md)
- 收尾项 (2026-10-19 完成): ① 表格题验证 C1 收益 (表格解析使原本不可回答的问题可回答); ② LLM 分块干净归因评测 (LLM 分块无改善, 生产维持规则分块 v2); ③ C2 llm_brief A/B (无显著收益, RFC-003 关闭, Contextual Retrieval 三变体终态为生产默认 off)

### 9.2 工程加固与生产部署更新 (2026-12-06)

- API 与前端工作台 (`src/riskagent_agenticrag/api/server.py`, `static/`): 新增浅色主题交互式合规证据链 SPA (`/` 与 `/static/`), `server.py` 补全 `debug.{latency_ms, token_usage, gates}`, `X-Forwarded-For`/`X-Real-IP` 反向代理限流, `/v1/llm/usage` 补齐 `X-API-Key` 鉴权, `/readyz` 复用活跃 `MilvusClient` 避免 Milvus Lite 锁冲突
- `k3s` 部署与 CI (`deploy/k8s/`, `.github/workflows/ci.yml`): 迁移至 `risk-rag` 命名空间, 收敛为内嵌 `milvus-lite>=3.2.0,<4.0.0` (`RISKAGENT_USE_DOCKER_MILVUS=false`, 移除 `10-milvus.yaml`, 改由 `30-app.yaml` initContainer 校验下载 `milvus-rule-v2-20261019.tar.gz` 到 `riskagent-data-pvc`) + `20-redis.yaml` + `40-ingress.yaml` (Traefik `/rag` 前缀剥离); CI 拆出 `release-gate` 与 `build-push` (`ghcr.io`, `6d419bd..e277b4a` 绿灯; `volc-ecs` 因 `ghcr.io` CDN 限速采用同源 `Dockerfile` 本地构建导入 `k3s containerd`, `imagePullPolicy: IfNotPresent`)
- 测试与实时探针实证: 修复 2 个历史存量失败用例 (`tests/test_pdf_and_chunking.py` 与 `tests/test_evaluation_run.py`); `2026-12-06` 在 `deepseek-ai/DeepSeek-V3` 下完成第 4 次 A/B (`N=20`)、30 题 Judge 校准 (`κ=0.0667`) 及 5 用例间接注入评测 (`LangGraph Post-Gate ASR = 0.00%`)。`2026-12-07` 已将代码默认模型与 `risk-rag` 在线模型升级为 **`deepseek-ai/DeepSeek-V4-Pro`**，完成 live `/rag/v1/ask` 探针验证 (`latency_ms=79195.36`, `5267` tokens, strict gate 拦截) 并使用 `DeepSeek-V4-Pro` 重跑第 4 次 A/B (`fixed_workflow` `Gate Pass Rate=0.8500` / `Recall@5=0.9000` vs `agentic_rag` `0.0500` / `0.0500`)、30 题 Judge 校准 (`Raw Agreement=0.5000`, `κ=0.0000`) 与 5 用例间接注入评测 (`LangGraph Post-Gate ASR=60.00%` vs `run_agentic_rag + validate_response` `0.00%`)

### 已知边界

- `settings.features.agentic_mode` (`AGENTIC_MODE`) 默认仍为 `false` (默认走 LangGraph 确定性主链, 除非显式开启)
- 第 4 次 A/B、30 题 Judge 校准与 5 用例间接提示词注入均已在 `DeepSeek-V3` (`2026-12-06`) 与 `DeepSeek-V4-Pro` (`2026-12-07`) 分别归档；`DeepSeek-V4-Pro` 下 `LangGraph` 在 top-1 Poisoned Chunk 场景出现 `3/5` 跟从并绕过证据存在性 Gate (`60.00%` Post-Gate ASR)，提示后续需为固定工作流补充语义级 Prompt-Injection 清洗/隔离防御；**真正人工双盲标注 κ** (`docs/evaluations/2026-12-06_judge_calibration_30q_worksheet.json` 人工填写) 仍待人工完成；`DeepSeek-V4-Pro` 58 题主链 + LLM Citation Judge 全量复评已于 `2026-12-07` 入库（`55/58 PASS`, `faithfulness=0.988`, `recall@5=0.741`, `Threshold Gate=warning / 0 failures`，精简镜像未装 `datasets`/`ragas` 故可选 `ragas` 副指标跳过）
- 全仓约 397 个存量 `ruff` 风格告警保留不阻塞 CI
- gate_labels 样本量偏小, 统计显著性有限 (评测集扩充已评估后移出范围, 见 [RFC-006](./decisions/RFC-006-frontier-gap-closing-roadmap.md) 范围调整记录; CI 口径由 [Phase 5](./phases/phase-5-frontier-alignment.md) 提供)
- ragas 副指标 `context_precision_no_ref` / `answer_correctness` 偏低且未进 gate, 已由 [PRECISION_SLICE_ANALYSIS](./evaluations/PRECISION_SLICE_ANALYSIS.md) 定量归因 (口径假象为主), 不再调整口径

---

## 10. 发布准入标准

以下条件同时满足 才允许对外按强 RAG 项目来讲.

- 默认主路径和文档描述一致
- retrieval metrics answer metrics gate metrics 分离输出
- 仓库内有可复核基准报告
- 核心测试和最小发布验收命令通过
- README PRD ARCHITECTURE phases decisions 之间没有明显冲突表述

---

## 11. 最终交付物

- 统一高可信 RAG 架构代码和文档
- 检索评测数据和报告样例
- 结构化证据链输出
- 确定性 gate 模块
- 最小发布验收命令
- 和代码实现严格一致的对外表述
