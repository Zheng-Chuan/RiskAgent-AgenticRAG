# 检索流程与证据校验

[AgenticRAG 首页](../README.md) · [文档索引](README.md)

当前默认技术栈：**阿里云百炼 DashScope `deepseek-v4.1-flash-1214`**（`enable_thinking=False`）+ **`text-embedding-v4`**（`dim=1024`，内嵌 Milvus Lite 3.2，`2,498` 条文本与表格切片）+ 远程 **`gte-rerank-v2`**。

> **口径声明**：本项目运行主链与评测流程**未使用第三方 `ragas` 库**（`pyproject.toml` 仅在可选 `[eval]` extra 中保留兼容接口，`enable_ragas` 默认为 `false`），所有回答质量、数字一致性与发布门禁均由自研代码和确定性规则完成；项目**不包含任何后训练或 RLHF 组件**。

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

- **证据版本与可见范围**。同页辅助表按来源、父章节、页码、文档版本和快照配对。明确指定行号、列号或档位时，只从表头或首列识别这些条件。若年份属于整张表，同页题注必须与完整表头、首条数据行和指定期间一致，且能从检索到的原文中唯一定位。已有时间轴时以时间轴为准。候选并列、版本冲突或条件仅出现在数据格时不自动补表。
- **缩写与章节上下文**。检索投影缺少片段顺序时，先回查同版本的唯一原文。仅当连续章节中的重复标题完整可见，且不截断主释义时，才补入上文。沿用相同的检索条数和上下文预算。实验控制见 `tests/unit/test_passage_scope.py`，覆盖设备手册、运输记录、相似表格与比较问法。

- **TARG 查询路由**：`assess_query_complexity()` 基于规则与金融术语词表评估问题复杂度，仅对短小非术语问题跳过检索，普通与复杂问题强制检索。
- **混合检索与精排**：Milvus Dense（`text-embedding-v4`）+ BM25 + RRF 融合 + 远程 `gte-rerank-v2` 精排 + 按文档/章节的多样性截断；多路改写与父块展开按查询复杂度触发。
- **CRAG 纠错与 SEAL-RAG 预算**：检索评分分为 `sufficient` / `insufficient` / `irrelevant` 三档，不足时触发改写或扩大 `top_k`，并用固定容量（`capacity=5`）按 `chunk_id` 去重替换最弱证据。
- **结构化输出与确定性门禁**：输出 `answer`、`citations`、`claims`、`evidence_set`、`decision_log` 与 `debug.{latency_ms, token_usage, gates}`；后置校验依次执行 **Refusal Gate**、**Evidence Gate**（含 `<untrusted_context>` 清洗与 `prompt_injection_detected` 拦截）与 **Numeric Gate**。
- **如何复核引用**。短预览 `snippet` 最多显示 300 个字符。若清洗后的可见原文可在当前切片中唯一定位，引用还提供 `quote`、`chunk_span` 与 `chunk_sha256`。先核对 `chunk_id` 和原切片 UTF-8 内容的 SHA-256，再按从零开始的 Unicode 字符下标截取左闭右开区间。父段扩展、重排后的表格或重复片段若无法唯一还原，系统不会生成位置。
- **跨页监管规则**。指定信用利差 vega 风险桶时，系统从相同版本的原文联引桶适用范围、分类表标题、对应行、权重条款及续段。缺少分类行、存在例外或同一条款出现不同权重时停止给出数值。相邻 delta 表和相关性矩阵不能替代分类表。
- **可选实验模式（`AGENTIC_MODE=true`）**：提供工具调用循环 `run_agentic_rag`，内置 `hybrid_search`、`semantic_search`、`keyword_search`、`structured_lookup`、`chunk_read`、`numeric_risk_lookup` 六个工具、跨工具 RRF 合并与 1 轮门禁失败自修复；因 A/B 实测成本与通过率均不如固定工作流，生产默认关闭。

## 跨轮提问与工具交接

从 FX 交易台切换到另一交易台时，请在新问题中明确本次交易台和日期。当前轮缺字段时不沿用上一轮的工具参数。两条问答路径都不重放聊天记录。对“它有什么特点”一类简单指代，只尝试从上一条用户定义问题提取单一概念，不把助手答复、历史数值和业务指令交给下游。复杂跨轮比较仍需重述范围。

工具循环按当前问题决定是否开放数字模拟工具，调用时固定为原问题。不同运行独立保存读者和工具轨迹。跨工具传递文档时保留实际提供的版本、发布者、内容摘要和快照。多个版本使用同一片段编号且证据冲突时停止融合。已发布的片段只能从相同来源版本提取父级和相邻内容。来源字段本身不授予读取权限。

在仓库根目录用 `python -m pytest -o addopts= -q tests/unit/test_turn_isolation.py` 检查这些边界。测试使用临时数据和固定工具调用，不需要模型。

## 同一问题换一种问法

检索时保留用户原问、模型改写和索引使用的结构化检索词。英文间接定义与双对象比较共用词条、概述和角色补查。补查只调整证据选择，回答、工具请求和门禁始终使用用户提交的全文。有歧义、多对象或复杂条件的问题继续走原始检索。数据源和索引格式保持不变。

- 模型改写或纠错预取改变显式版本、数值、日期或部分范围词时，回退到原始问句。当前检查针对字面条件，不能判断所有近义改写和逻辑等价性。
- 纠错扩展仅复制本次调用使用的检索配置，客户端和只读索引继续复用。扩大候选池时保留原先更宽的检索层，避免上次请求改变下一次的证据预算。
- 复盘时从 LangGraph 的 `debug.evidence_search.candidate_paths` 查看每轮真实检索输入的摘要、原问或改写标记、证据来源及版本，再对照 `selected_ids` 区分召回和筛选阶段。记录的是进入预算前的每轮候选，未含内部各路全部原始向量得分。最终仍须核对实际可见引文。

## 诚实说明：当前取舍与已知限制

1. **严格门禁的误伤与拦截权衡**：Dev 58 题中 9 题被拦截（`15.5%`），Held-out 24 题中 9 题被拦截（`37.5%`）；词面规则门禁宁可拦截也不放行无出处数字，但也会把带非检索参考片段的合规拒答判为 `evidence_not_supporting`。
2. **证据完整性与数据篡改边界**：`Evidence Gate` 校验的是“回答是否忠于检索上下文”，无法识别检索文本本身被注入的逼真假表格（`table_numeric_tampering`）；`numeric_risk_lookup` 工具目前对接本地模拟台账（`mock_risk_tool.py`），非真实行情/仓位数据库。
3. **重排收益与召回边界**：58 题全量中 `retrieval_rerank_uplift = -0.069`，远程重排在部分法规原文段落上并不总比 RRF 更优；`retrieval_recall_at_5` 在 Dev 为 `0.707`、Held-out 域内为 `0.650`。
4. **评测与工程边界**：离线回归使用 `EMBEDDINGS_PROVIDER=hash`，只验证代码契约与门禁逻辑，不代表真实语义检索精度。

<a id="maintenance-20270101"></a>

## 引用标识、数值事实和工单权限

### 路由在前，核验在后

“对冲后为什么还会有波动率风险”可以检索知识。要求核实某笔成交或工单时，必须由业务系统提供可信来源。混合请求不能靠解释概念绕开实际工单的读取限制。歧义需要澄清。[对冲分流](../src/riskagent_agenticrag/tools/hedge.py) · [路由反例](../tests/unit/test_hedge_routing.py)

1. 生成阶段尽量保留原文限定条件，避免复制文档头。应用负责附加引用。
2. [引用解析](../src/riskagent_agenticrag/rag/inline_refs.py)仅在本次证据集中解析中文或英文标记。完整引用需来源和片段匹配，简写必须唯一。带段落号的片段简写还要核对原文。未知或歧义的显式标识不能靠相似文本补绑。
3. [事实构造](../src/riskagent_agenticrag/rag/agentic_primitives.py)保留长句尾部。移除已确认的元数据后，正文里的比例、金额和限定条件继续经过[原有校验](../src/riskagent_agenticrag/validators/gates.py)。分词仅在请求内复用，跨请求不共享证据内容。

例如，文档片段标识中的数字不应被当作保证金比例。引用正确但比例被改写时仍应拒答。见[数字、伪造来源及歧义测试](../tests/unit/test_bound_references.py)。

### 如何解读这次实测

同一组 6 份历史原答和证据，原先通过 1 份，修复后通过 4 份。4 次数字误判消除后，仍有 2 份因文本支撑不足被拦截。另一次百炼三题配对中，返回有引用回答的题数由 1 增至 3。Vega 的定义有依据，但对 Delta 对冲后仍有风险的因果解释还不完整。不能用这三题代替语义准确率。

评测端的[诊断汇总](../src/riskagent_agenticrag/evaluation/_diagnostics.py)复用单题计算结果。排查时分别保留检索、事实支撑和交付状态，避免把“有引文”当作“答全了”。
