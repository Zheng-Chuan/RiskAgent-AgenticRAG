# RiskAgent-AgenticRAG Resume Notes

## 1. 项目一句话

面向金融风控知识问答场景的高可信 RAG 系统.  
核心卖点是 `检索可信` `回答带证据` `评测可复现` `回归可审计`.

---

## 2. 最适合对外讲的能力

- 统一 LangGraph 主链把 `rewrite` `retrieve` `critique` `revise` `synthesize` `validate` 收到同一条可审计流程里
- 统一检索主链默认包含 `hybrid retrieval` `query intelligence` `advanced index`
- 检索层同时利用 `dense` `BM25` `RRF` `cross-encoder rerank` 和 `diversity select`
- 输出层不是只有 answer 还会产出 `citations` `claims` `evidence_set` `decision_log` 及 `debug.{latency_ms, token_usage, gates}`
- 评测层把 `retrieval` `generation` `gate` 三层分开统计
- 发布层有最小离线回归、CI (`release-gate` + `build-push`) 与阈值门禁, 并在 `k3s` `risk-rag` 命名空间以 Milvus Lite 3.2 + Redis + Traefik `/rag/` 对外提供交互式证据链 SPA (`api/static/`)

---

## 3. 最好主动承认的边界

- 这个项目不是通用 Agent 平台 (`settings.features.agentic_mode` 默认 `false`, 生产走 LangGraph 确定性主链)
- 工具增强目前是窄场景的数值型风险补充 不是无边界 tool use
- 运行时 Evidence Gate 严格拦截缺少证据支撑的数值声明 (如 live `/rag/` 探针实测 `evidence_numeric_mismatch` 会直接返回 `status: failed`)
- LLM-as-Judge Cohen's κ 校准与间接提示词注入对抗评测尚待补齐 (计划 2026-12-08 排期), 仓库 ~397 条存量 `ruff` 风格告警暂不专项治理
- 当前最强的部分是检索 召回 证据链和评测闭环
- 第一轮已于 2026-08-25 收口 (P0-P2 范式全部落地验收, RAPTOR 与 Agentic RAG 完整迁移经评估后取消); 第二轮前沿对齐 (Phase 5 / RFC-006) 于 2026-10-19 收口: bootstrap 置信区间 / 长上下文基线 (rag_main 胜出) / PDF 表格解析 (实证使仅存于表格的事实可检索) / Contextual 三变体 A/B (终态 off) 全部落地验收

---

## 4. 面试时推荐主动说的话

- 我们没有把项目做成巨无霸 Agent 平台 而是主动把边界收敛到了高可信 RAG
- 这个项目最关键的不是多加一个 fancy retriever 而是把 retrieval generation gate evaluation 拆清楚
- 默认主链固定走统一检索链 这样评测口径和发布门禁才稳定
- 我们对外更强调 evidence first 和 evaluation first 而不是 demo first

---

## 5. 文档回链

- 架构主链: [ARCHITECTURE.md](./ARCHITECTURE.md)
- 产品总纲: [PRD.md](./PRD.md)
- 长期方向: [STRATEGY.md](./STRATEGY.md)
- 技术决策: [decisions/](./decisions/)
- 阶段规划: [phases/](./phases/)
