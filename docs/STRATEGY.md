# RiskAgent-AgenticRAG Strategy

## 1. 战略目标

把 `RiskAgent-AgenticRAG` 做成一个非常强的高可信 RAG 项目.  
核心竞争力不是花哨的 Agent 编排.  
核心竞争力是下面 6 件事.

- 检索召回强
- 证据链清楚
- 评测可信
- 回归可比较
- 链路可观测
- 范式可持续

---

## 2. 战略边界

### 2.1 我们要做什么

- 做金融文档问答里的强检索和强召回
- 做高可信回答和结构化证据链
- 做 retrieval first 的评测和发布门禁
- 做可复现的索引 评测 报告和回归
- 做全链路可观测 (退化告警经评估后不做, 见 [RFC-002](./decisions/RFC-002-observability-full-chain-trace.md))
- 选择性引入业界最新 RAG 范式 (第一轮 2026-08-25 收口; 第二轮 2026-10-19 收口, 见 [RFC-006](./decisions/RFC-006-frontier-gap-closing-roadmap.md))

### 2.2 我们不做什么

- 不做巨无霸 Agent 平台
- 不做无边界工具扩展
- 不做和检索召回关系很弱的功能堆砌
- 不把系统演化成通用工作流编排产品

---

## 3. 核心差异化

### 3.1 统一检索主链

- 统一主链便于评测和回归
- 运行时不再切多套对外 mode
- 复杂度压回同一条可验收链路

### 3.2 证据优先

- 回答不是只有自然语言
- 还要有 `citations` `claims` `evidence_set` `decision_log`
- 后置 gate 负责把 refusal evidence numeric 这几类失败拦住

### 3.3 评测先行

- 检索和生成要分开评
- 指标和报告必须可回放
- 发布门禁依赖报告 而不是演示主观感受

### 3.4 范式前沿

- 项目期内追踪并选择性引入了学术界 2025-2026 RAG 范式: Contextual Retrieval (已实现默认关闭) / CRAG / TARG / SEAL-RAG 已落地, Agentic RAG 检索工具化已实现 (默认关闭), RAPTOR 评估后取消
- 第二轮前沿对齐 (Phase 5, 2026-10): bootstrap 置信区间入评测与 gate / 长上下文基线对比 (rag_main 胜出) / PDF 表格感知解析入索引 (chunk_type=table, 已实证使仅存于表格的事实可检索) / Contextual Retrieval 三变体 A/B (终态: 生产默认 off). 2026-10-19 连同收尾项 (表格题入集 58/58, LLM 分块归因评测不采用, llm_brief 无显著收益) 一并收口, 见 [RFC-006](./decisions/RFC-006-frontier-gap-closing-roadmap.md)
- 不盲目追新, 只引入能直接提升召回/精度/效率的范式

---

## 4. 2026 时间点的判断

- 对这个项目最值钱的不是继续堆重型 agent 流程
- 更值钱的是把 `qrels` `检索充分性判断` `索引一致性` `rerank` `领域评测` 做硬
- Enhanced RAG 在很多真实场景下仍然比重型 agentic RAG 更稳 更便宜 更容易验收
- 项目期内已吸收新范式的优点 (CRAG/TARG/SEAL-RAG 等), 未停留在 2023 年的 Advanced RAG 水平

---

## 5. 已完成的投入 (第一轮, 2026-08-25 收口)

### 5.1 第一优先级 (P0)

- Contextual Retrieval: 已实现, 默认关闭 (Qwen3-Embedding-4B 下 briefs 稀释术语信号), 见 [RFC-003](./decisions/RFC-003-contextual-retrieval.md)
- retrieval eval 从宽松 text 匹配升级到 chunk_id 级 evidence unit
- 索引和 retriever cache 版本化一致性机制 (schema fingerprint 拆分)

### 5.2 第二优先级 (P1)

- CRAG 纠错检索: Self-RAG 升级为三档评估, ON/OFF/混合三组 A/B 数据闭环, 混合策略已上线生产 ([RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md))
- TARG 自适应门控: 简单查询跳过 fanout, 金融术语词表修复 12 题误判 ([RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md))
- 数值型问题上的 typed evidence 和 numeric gate
- token latency budget 与降级策略

### 5.3 可观测性 (跨阶段基础设施)

- 全链路 trace: 每次请求的 rewrite -> retrieve -> critique -> revise -> synthesize -> validate 全过程可追踪
- 检索诊断: dense/sparse/rerank/diversity 每个环节的延迟 返回数 过滤原因
- 退化告警未实现 (收口决策: 不做, 质量退化依赖人工跑评测), 见 [RFC-002](./decisions/RFC-002-observability-full-chain-trace.md)

### 5.4 第三优先级 (P2)

- SEAL-RAG 替换式检索: capacity=5 预算制替换, 跨轮 dedup 修复后 50 题 0 重复 ([RFC-001](./decisions/RFC-001-retrieval-hardening-roadmap.md))
- RAPTOR 递归摘要树: 已取消 (评测集无宏观题型, 收益无法验证)
- Agentic RAG 范式迁移: 检索工具化阶段一已实现 (默认关闭), 完整迁移已取消, 见 [RFC-004](./decisions/RFC-004-agentic-rag-paradigm.md)

### 5.5 范式落地时间线 (实际)

P0-P2 计划于 2026 Q3 起排期, 实际全部在 2026-08-25 前完成闭环 (v10b gate 首次全绿 -> v10d 50/50 -> v10f 混合策略上线), 未启动方向 (RAPTOR / Agentic RAG 完整迁移 / 退化告警) 经评估后取消, 第一轮收口. 第二轮 (Phase 5 / RFC-006) 于 2026-10-06 重开, 四项主线 2026-10-18 落地, 收尾项 2026-10-19 完成, 第二轮收口.

### 5.6 工程化部署与待决差距 (2026-12-06)

- 交付收口: API 服务完成代理感知限流、`X-API-Key` 鉴权与 `debug.{latency_ms, token_usage, gates}` 透出, 并提供轻量级浅色主题合规证据链 SPA (`src/riskagent_agenticrag/api/static/`, 只做证据透明化展示, 不扩张通用平台功能); `k3s` 部署迁移至 `risk-rag` 命名空间并收敛为内嵌 Milvus Lite 3.2 (`RISKAGENT_USE_DOCKER_MILVUS=false`) + Traefik `/rag/` 网关
- 诚实保留待决差距: `settings.features.agentic_mode` 生产默认保持 `false`; LLM-as-Judge 人工一致性校准 (Cohen's κ) 与间接提示词注入 (indirect prompt injection) 对抗用例待 2026-12-08 排期补齐; 存量 ~397 个 `ruff` 风格告警不阻塞主链与 CI

---

## 6. 一句话战略口径

`RiskAgent-AgenticRAG` 不是要做一个无边界 Agent 系统.  
它要做的是一个在金融文档问答场景里 检索强 召回强 证据硬 评测硬 链路可观测 范式可持续 的顶级 RAG 项目.
