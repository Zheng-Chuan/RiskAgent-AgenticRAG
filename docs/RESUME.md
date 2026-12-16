# 简历表述参考（RESUME）

> 所有数字与能力均与 2026-12-16 仓库代码及 `docs/evaluations/2026-12-16_*` 实测报告严格对齐，可直接用于简历撰写与背景描述。

---

## 1. 项目一句话定位

面向金融风控与监管合规文档问答的高可信 RAG 系统：通过 LangGraph 有限状态机、Milvus 混合检索与确定性三道门禁，解决金融专业术语漏召回、数值幻觉和间接提示词注入问题。

---

## 2. 推荐展示的核心工作与实测结果

- **架构收敛与工程取舍**：以 `LangGraph` 构建 `rewrite (TARG) -> retrieve_and_critique (CRAG + SEAL) -> revise_query -> synthesize -> validate` 确定性主链；并基于自建 `agentic_rag_runner`（6 个检索/风控工具 + RRF 合并 + 1 轮自修复）完成 20 题分层 A/B 实测，证实固定工作流在门禁通过率上领先 `+25 pp`（**80.00% vs 55.00%**）且 Token 消耗仅为自由 Agent 循环的 **1/6**（`2,232` vs `13,639`），据此在生产保留 `AGENTIC_MODE=false`。
- **混合检索与表格解析**：基于阿里云百炼 `text-embedding-v4`（1024 维，Milvus Lite 3.2 内嵌 `2,498` 切片）+ BM25 + RRF + 远程 `gte-rerank-v2`，结合 `pdfplumber` 独立表格切片、金融术语词表路由与 `capacity=5` SEAL-RAG 去重预算，使多轮检索零重复占位且冷启动零本地 `torch` 依赖。
- **确定性质量门禁与防注入**：实现段落级 `chunk_id` 引用绑定与 `Refusal / Evidence / Numeric` 三道确定性门禁，核验声明词面支撑与数值出处一致性；通过 `<untrusted_context>` 隔离与 `prompt_injection_detected` 拦截，在 5 类间接提示词注入对抗测试中实现 **Raw Follow 0/5、Post-Gate ASR 0/5 (0.00%)**。
- **独立评测与发布门禁（无 `ragas`、无 RLHF）**：在 DashScope `deepseek-v4.1-flash-1214`（`enable_thinking=False`）下完成 58 题全量复测：**Gate 通过 51/58 (87.9%)、空回答 0/58、`Threshold Gate = PASS`、句级忠实度 `0.952`、数字一致性 `1.000`、`Recall@5 = 0.707`、`P50 = 3.94s / P95 = 5.91s`**。同时通过 30 题校准实验测得 `LLMJudge` 与确定性门禁 `Cohen κ = 0.0698`，主动将其降级为非门禁辅助诊断（`gating_eligible=False`）。
- **服务化与 k3s 部署**：基于 FastAPI 提供 `/v1/ask`、`/v1/chat`、`/readyz`（复用活跃 MilvusClient 防锁冲突）、Prometheus `/metrics` 与合规证据链前端工作台；通过 `k3s`（`risk-rag` 命名空间）+ Traefik `/rag/` 网关 + `initContainer` SHA256 校验快照部署上线。

---

## 3. 主动坦诚的边界（面试加分项）

- 58 题中有 7 题（`12.1%`）因回答引入原文片段未覆盖的年份或计算数字被严格门禁拦截，项目选择宁可拦截不放行。
- `numeric_risk_lookup` 工具目前连接的是本地模拟交易台风险数据（`mock_risk_tool.py`），非生产实时行情库。
- 30 题校准目前是 `LLMJudge` 与确定性门禁对齐，`30q_worksheet.json` 的真实人工双盲标注待补充。
- 项目未做模型微调/RLHF，也未使用 `ragas` 库，全部指标和门禁由项目自研代码实现。

---

## 4. 关联文档

- 架构细节：[ARCHITECTURE.md](./ARCHITECTURE.md)
- 产品边界：[PRD.md](./PRD.md)
- 战略取舍：[STRATEGY.md](./STRATEGY.md)
- 评测台账：[evaluations/EVALUATION_LOG.md](./evaluations/EVALUATION_LOG.md)
