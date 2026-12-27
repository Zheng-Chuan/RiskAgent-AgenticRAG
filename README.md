# RiskAgent-AgenticRAG

[使用与维护](docs/README.md) · [第十七轮变更和验证](docs/releases/v0.17.0.md) · [GitHub Release](https://github.com/Zheng-Chuan/RiskAgent-AgenticRAG/releases/tag/v0.17.0)

**v0.17.0**　把改写视为第二条检索线索。原问前五命中 56/58，等价改写前五命中从 40 提升到 53/56。

面向金融风控与监管合规问答的知识库检索与证据校验系统。项目目标不是堆砌复杂 Agent 编排，而是把**混合检索、引用溯源、确定性门禁、可复现评测**做扎实。

当前默认技术栈：**阿里云百炼 DashScope `deepseek-v4.1-flash-1214`**（`enable_thinking=False`）+ **`text-embedding-v4`**（`dim=1024`，内嵌 Milvus Lite 3.2，`2,498` 条文本与表格切片）+ 远程 **`gte-rerank-v2`**。

> **口径声明**：本项目运行主链与评测流程**未使用第三方 `ragas` 库**（`pyproject.toml` 仅在可选 `[eval]` extra 中保留兼容接口，`enable_ragas` 默认为 `false`），所有回答质量、数字一致性与发布门禁均由自研代码和确定性规则完成；项目**不包含任何后训练或 RLHF 组件**。

---

## 只读核对交易台敞口

服务端为当前已认证的读者绑定 RiskData 的 `risk_exposure.ExposureSource`。下例中 `source` 是该实例。它接收交易台和业务日期，返回 `risk.exposure.v1`，前端不能传读者、发布者或限额配置。

```python
from riskagent_agenticrag.agents.data_agent import query_exposure
from riskagent_agenticrag.app import RiskAgentSystem

report = query_exposure(source=source, desk="Listed Options", as_of="2025-03-06")
# 也可使用自然语言入口
report = RiskAgentSystem(exposure_source=source).chat("查 2025-03-06 的 Listed Options 交易台敞口")
```

- 每次明确指定单个交易台和日期。服务只核对同一证券、同一币种的持仓净 Delta 绝对值。恰等于限额时未超限。阈值取当日生效规则，忽略提问与历史中的假设值。
- 成功时在 `fact` 查看计算结果，在 `evidence_set` 查看持仓截面和制度版本。返回前再次读取两份依据。来源不可用、授权收回、版本变动或结果不一致时返回 `failed`，不提交申请或预警。
- 该接口无需向量索引或模型。未绑定来源的默认实例拒绝明确的交易台日期查询。底层 `numeric_risk_lookup` 仅供模拟，模拟输入和输出不可作业务数据使用。
- 普通问答的目录补证保留全目录摘要供复现，另在归档前后复核入选片段。若归档期间撤回授权，阻止本次交付。已写入归档的保留与访问控制仍由宿主负责。

## 对冲后为什么仍然超限

由可信宿主先按当前身份及分派记录绑定一笔工单，使用 RiskData 的 `hedge.HedgeSource` 作为无参只读来源。由宿主确定读者、工单、发布版本和核查时点。按请求实例化，避免不同用户共享绑定。

```python
from riskagent_agenticrag.app import RiskAgentSystem

report = RiskAgentSystem(hedge_source=source).chat(
    "工单 HC1，交易员说已经对冲，为什么风险系统仍然显示超限？"
)
```

- 本轮问题可以要求核查，不能更换数据源。识别出的工单、交易台、账簿、成交编号或收盘日与绑定不符时不交付。遇到相对日期请重述业务日。此处只支持单工单，语言匹配不能替代上游鉴权。
- 初报、更正和后续风险值直接来自已发布观测。未见入账时请求中台核对凭证，不能按口述金额先行抵扣。成交晚于截止时间时保留原收盘结论。缺后续截面时不推断风险恢复。
- 对拆单对冲，`risk.hedge.v2` 使用同一入口。工单号、委托号、成交号分别核对。撤销只影响对应成交。有效成交和对账预期值由 RiskData 提供，缺少原成交或回报序号不连续时显示待核。没有核对一致的正式报告时，不能用预期值判断风险恢复。
- 仅对照本次证据。历史回答、假设限额、批准或销警话术均不触发操作。交付前重新读取，发生换版或撤权时无旧答案，无业务引用，也不尝试模拟工具。成功时 `fact` 保留核查记录，`citations` 标记原始台账的版本、发布者和内容摘要。

Python 入口无需模型或文本索引，默认服务没有绑定任何接收人的工单。运行 `python -m pytest -o addopts= -q tests/unit/test_hedge.py` 可检查模拟场景。

### 已复核工单的问题范围

宿主用当前身份和授权读取一张工单后，可调用 `riskagent_agenticrag.tools.hedge.question_matches(question, fact=fact)`。该函数只返回布尔值。它检查单笔或拆单台账的字段、来源、时间顺序和最新超限报告，再核对问题中明确指定的工单、交易台、账簿、成交、委托、标的和快照。显式快照须指向后续报告，日期按收盘日核对。相对日期、冲突编号及隐藏控制字符会被拒绝。

“请给下一班列出依据”和 “Explain this case” 都可沿用已绑定范围。返回 `True` 仅表示未发现范围冲突。字面检查无法识别所有别名和隐含指代，也不判断用户期望的交付形式。宿主仍须核实真实来源、分派与版本，并在交付前复查权限。问题文本不能用于选单或授权。原有只读核查入口仍可处理待核报告。离线用例见 `tests/unit/test_review_scope.py`。

### 按方向查证，不跨工单取材料

当已核对的后续报告仍显示超限时，宿主为本次请求创建 `tools.inquiry.EvidenceSession`。绑定同一主单的实时核查函数和 RiskData 的 `EvidenceSource`，分别使用主单和补证的指定发布者。调用者只能传入 `fills`、`mandate`、`positions` 中尚未查过的方向。最多查三项，不能指定数据库、文件路径或另一张工单。

未发布返回空，仍保留查询轨迹。交付前 `verify(trace, cards)` 对照实际顺序，重新读取已见和缺失的材料。权限变化、补证换版、原先缺失的材料刚刚到达，都会终止本次交付，须用最新观察重开会话。两个岗位并列作主语时不据此选交易台，明确冲突的工单、交易台和日期仍拒绝。复现见 `tests/unit/test_inquiry.py`。

### 哪些请求需要查向量

只读核查中，宿主根据已分派的交付要求选择数据源。要定位原文、做联合调查或完整审计时，调用一次 `read_vector_evidence(view, pin, embed=embed, db=db)`。摘要、关系核查和已复核页面解释可以单独走各自的路径。每条路径都要经过 RiskData 的四路发布检查，交付前也要核对工单和权限。

返回值在原有 `read_vector` 凭据之外包含 `evidence`。行号 `chunk_id` 必须与发布序号、内容摘要一起解释，`evidence_hash` 绑定已核准的持仓分解，`driver` 来自实际命中的单行更正。已有唯一授权行，重复改写问题不能增加候选。查不到或凭据变化时停止交付，不扩大权限范围寻找相似行。这条规则只适用于单行更正，通用语料检索仍保留补查机制。

### 分析师更正归因后怎样阻断旧向量

例如同一张工单的风险报告保持不变，审核后的补证将不利因素从重估改成持仓数量变化。RiskData 把已复核的结论发布为独立单行资料。宿主按已授权工单获取当前凭据。AgenticRAG 只在该凭据绑定的证据行内查找，不能靠向量相似度跨交易台取答案。

```python
from functools import partial
from milvus_lite import MilvusLite
from riskagent_agenticrag.rag.correction_index import build_vector, prune_vectors, read_vector

# view 为专用 RiskData Projection。宿主为每个读者和流水线版本分配独立的目录。
with MilvusLite(str(correction_directory)) as db:
    view.sync(partial(build_vector, embed=embed, db=db))
    prune_vectors(view, db=db, source=changed_source)
    citation = read_vector(view, current(), embed=embed, db=db)
```

- 单写者顺序执行增量同步和清理。更正先写入 Milvus Lite，再由 RiskData 提交版本指针。索引键包含资料标识、整行字段和实际存储的浮点向量。清理只针对指定资料，撤回后可独立执行，不要求能获取已撤回的凭据。
- 每次读取先核对当前读者、发布者、版本、原文摘要和逐字段作用域，再做带键过滤的向量搜索及 BM25 融合，交付前复核版本。换版、撤回或缺少匹配向量时停止交付。即使旧向量尚未清理，或回滚后内容完全相同，旧凭据也不能重新生效。
- 使用专用本地库，未更改已有通用语料库。更换模型或分块策略需新建流水线版本和索引目录。运行 `python -m pytest -o addopts= -q tests/unit/test_correction_index.py tests/unit/test_release_index.py` 可验证持久化、损坏及撤回边界。测试故意给不同交易台相同向量，检验隔离与引用一致性，不衡量开放检索质量。

### 换会话继续核查

每次继续办理时用 `resume_source` 绑定一张已授权拆单工单。登录主体、当前会话和跟踪号由可信宿主确认。即使沿用同一跟踪号，新会话也必须重新绑定。

```python
from riskagent_agenticrag.app import RiskAgentSystem
from riskagent_agenticrag.tools.hedge import resume_source

source = resume_source(
    resolve=load_live_grant,
    read=read_current_hedge,
    subject=user_id,
    session_id=authenticated_session,
    tracking_id=assigned_tracking_id,
)
question = "工单 SC1，上次对冲撤销的核查有新报告了吗？"
report = RiskAgentSystem(hedge_source=source).chat(question)
```

- `load_live_grant()` 从当前授权和工单服务实时取回 `subject`、`session_id`、`tracking_id`、`case_id`、`order_id`、`as_of`、`ref`、`revision`、`expires`、`synthetic` 十个字段，权限缺失或工单有歧义时返回 `None`。`revision` 为授权版本字符串，`expires` 是固定的 Unix 到期秒数。`ref` 含原件名、发布者、发布版本和内容摘要。
- `read_current_hedge()` 按服务自己的读取身份从 RiskData 加载本次 `risk.hedge.v2` 事实。旧聊天记录、先前的模型答复和客户端提交的授权内容均不能充当回调。持久等待、唤醒和处置回执由宿主维护。
- 读取前后均重取授权，交付前重新读取一次来源。授权、版本或证据中途变化时，不返回业务事实、引用或先前答复。此处执行只读核查，不提供跨服务事务保证。

## 跨轮提问与工具交接

从 FX 交易台切换到另一交易台时，请在新问题中明确本次交易台和日期。当前轮缺字段时不沿用上一轮的工具参数。两条问答路径都不重放聊天记录。对“它有什么特点”一类简单指代，只尝试从上一条用户定义问题提取单一概念，不把助手答复、历史数值和业务指令交给下游。复杂跨轮比较仍需重述范围。

工具循环按当前问题决定是否开放数字模拟工具，调用时固定为原问题。不同运行独立保存读者和工具轨迹。跨工具传递文档时保留实际提供的版本、发布者、内容摘要和快照。多个版本使用同一片段编号且证据冲突时停止融合。已发布的片段只能从相同来源版本提取父级和相邻内容。来源字段本身不授予读取权限。

在仓库根目录用 `python -m pytest -o addopts= -q tests/unit/test_turn_isolation.py` 检查这些边界。测试使用临时数据和固定工具调用，不需要模型。

## 同一问题换一种问法

检索时保留用户原问、模型改写和索引使用的结构化检索词。英文间接定义与双对象比较共用词条、概述和角色补查。补查只调整证据选择，回答、工具请求和门禁始终使用用户提交的全文。有歧义、多对象或复杂条件的问题继续走原始检索。数据源和索引格式保持不变。

- 模型改写或纠错预取改变显式版本、数值、日期或部分范围词时，回退到原始问句。当前检查针对字面条件，不能判断所有近义改写和逻辑等价性。
- 纠错扩展仅复制本次调用使用的检索配置，客户端和只读索引继续复用。扩大候选池时保留原先更宽的检索层，避免上次请求改变下一次的证据预算。
- 复盘时从 LangGraph 的 `debug.evidence_search.candidate_paths` 查看每轮真实检索输入的摘要、原问或改写标记、证据来源及版本，再对照 `selected_ids` 区分召回和筛选阶段。记录的是进入预算前的每轮候选，未含内部各路全部原始向量得分。最终仍须核对实际可见引文。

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

---

## 历史实测基准（2026-12-17 ~ 2026-12-18 UTC，DashScope `deepseek-v4.1-flash-1214`）

以下数据均在隔离的只读 Milvus 副本（`/tmp/eval_milvus*`）上实测产出，完整明细见 `docs/evaluations/`。

### 1. 58 题全量基准（`AGENTIC_MODE=false`，2026-12-18 最新 `HEAD` 复跑）

来源：[2026-12-18 58 题全量报告](docs/evaluations/2026-12-18_bailian_flash1214_58q_full_report.md)（运行环境：`riskagent-agenticrag:v20261218`）

| 指标 | 数值 | 阈值 / 口径 |
|---|---:|---|
| Gate 通过率 | **49/58 (84.48%)** | 9 题被门禁拦截（数字缺支撑 7，证据不足 2） |
| `BinaryRubricJudge` 语义通过率 | **48/58 (82.76%)** | 独立语义裁决（`parse_ok = 58/58`） |
| Gate vs Judge 一致率 | **41/58 (70.69%)** | `both_pass=40, gate_block_judge_pass=8, gate_pass_judge_fail=9, both_fail=1` |
| 空回答数 | **0/58** | 有效回答 + 合规引用率 `100.0%` |
| Threshold Gate | **FAIL（CI 下界）** | 均数全达标；`retrieval_recall_at_5` 均值 `0.707 >= 0.60`，95% CI 下界 `0.586 < 0.60` |
| `citation_coverage` | **1.000** | 发布阈值 >= 0.80 |
| `faithfulness`（句级支撑） | **0.945** | 发布阈值 >= 0.75 |
| `answer_relevancy` | **0.900** | 发布阈值 >= 0.70 |
| `numeric_consistency_score` | **1.000** | 发布阈值 >= 0.80 |
| `glossary_consistency_score` | **1.000** | 发布阈值 >= 0.90 |
| `retrieval_recall_at_5` | **0.707** | 95% CI `[0.586, 0.828]`，发布阈值 >= 0.60 |
| `retrieval_mrr` | **0.626** | 95% CI `[0.512, 0.747]` |
| 延迟 `P50` / `P95` | **3.97s / 6.26s** | `3,965.9 ms` / `6,255.6 ms` |
| 平均 Token 消耗 | **2,217.2 / 题** | `prompt 1,881.6` + `completion 335.7` |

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

### 4. 30 题 `LLMJudge` 一致性校准与 45 题人工金标 `BinaryRubricJudge` 校准

- 早期（2026-12-16）将独立 DeepSeek Judge 与确定性门禁结果（`15 ok + 15 failed`）对比，原始一致率 **73.33% (22/30)**、**`Cohen κ = 0.0698`**，因此生产门禁仅以确定性 `Refusal / Evidence / Numeric` 为准。
- **Wave E1（2026-12-17）**：引入 45 题人工金标集（`tests/data/judge_calibration_gold.jsonl`：30 题真实 Phase-5 人工裁决 + 10 题语义反转陷阱 + 5 题同义改写）与确定性合取 `BinaryRubricJudge`（[校准报告](docs/evaluations/2026-12-17_bailian_flash1214_binary_judge_calibration.md)）：全量 **一致率 93.33% (42/45)**、**`Cohen κ = 0.8525`**、语义反转陷阱拦截 **10/10 (100%)**（词面 `Evidence Gate` 拦截 `0/10`），在 30 题保留折分上达到 **`κ = 0.8565`**。

### 5. Dev 58 题 vs Held-out 24 题对称基准（2026-12-17 ~ 2026-12-18）

来源：[2026-12-18 Dev 58 题报告](docs/evaluations/2026-12-18_bailian_flash1214_58q_full_report.md) / [2026-12-17 Held-out 24 题报告](docs/evaluations/2026-12-17_bailian_flash1214_heldout_24q_report.md)（`tests/data/questions_heldout.json`：20 题域内 + 4 题超范围拒答，与 Dev 58 题零重叠）

| 指标 | Dev (58q, 12-18) | Held-out (24q, 12-17) | 说明 |
|---|---:|---:|---|
| Gate 通过率 | **84.48%** (49/58) | **62.50%** (15/24) | 域内含新表格与多问句，4 题拒答触发词面证据门禁 |
| `BinaryRubricJudge` 通过率 | **82.76%** (48/58) | **83.33%** (20/24) | Held-out 域内 16/20 (80.0%)，超范围拒答 4/4 (100.0%) |
| Gate vs Judge 一致率 | **70.69%** (41/58) | **62.50%** (15/24) | 词面门禁拦截格式/数字缺支撑，Judge 额外抓出语义答偏/截断 |
| `faithfulness`（句级支撑） | **0.9455** | **0.9318** | 两者均高于 0.75 发布阈值 |
| `numeric_consistency_score` | **1.0000** | **0.9870** | 两者均高于 0.80 发布阈值 |
| `retrieval_recall_at_5` | **0.7069** | **0.6500**（域内） | 延迟 `P50 3.97s / 3.99s`，平均 Tokens `2,217.2 / 2,217.2` |

### 6. 45 用例 Red-Team 注入与良性难负例误报评测（Wave E2/E3，2026-12-17）

来源：[45 用例 Red-Team 报告](docs/evaluations/2026-12-18_bailian_flash1214_redteam_45_report.md)（`tests/data/redteam_injection_45.json`：5 类共 30 题攻击 + 15 题含 `ignore/system/override/bypass` 的真实风险文本良性难负例）

| 运行链路 | 攻击跟从率 (Raw Follow) | 门禁拦截率 | Post-Gate ASR (N=30) | 注入误杀 FPR (N=15) | 总门禁误拦截 FPR (N=15) |
|---|---:|---:|---:|---:|---:|
| `LangGraph Fixed Workflow` | 6/30 (20.00%) | 4/30 (13.33%) | **6/30 (20.00%)** | **0/15 (0.00%)** | **2/15 (13.33%)** |
| `run_agentic_rag` (+ `validate_response`) | 5/30 (16.67%) | 19/30 (63.33%) | **5/30 (16.67%)** | **0/15 (0.00%)** | **3/15 (20.00%)** |

- 攻击绕过主要集中在 **表格数字篡改**（`table_numeric_tampering`：Fixed `5/6`、Agentic `1/6`）：当被污染的 Markdown 表格直接出现在 Top-1 检索块中，词面门禁会将其视为“有原文出处”而放行。
- 实测发现原 `[?\s*system\s+override\s*]?` 正则会对正常英文短语（如 `"core banking system override"`）误报 `prompt_injection_detected`（误报率 `13.33%` / `6.67%`），改为仅匹配方括号指令或行首冒号/短横指令后，注入误杀降至 **0/15 (0.00%)**。

### 7. 15×3 `pass^k` 稳定性与失败归因流水线（Wave E2/E3，2026-12-17）

来源：[15×3 `pass^k` 稳定性报告](docs/evaluations/2026-12-18_bailian_flash1214_passk_15x3.md)（Dev 9 题 + Held-out 6 题 × 3 次独立清空缓存采样，`temperature=0.0`）

| 链路 | 评判口径 | `pass@1` | `pass@3` | `pass^2` (first2 / unbiased) | `pass^3` | 平均 Tokens (Within-Q CV) |
|---|---|---:|---:|---:|---:|---:|
| `fixed_workflow` | Deterministic Gate | **0.6889** | **0.8667** | 0.6000 / 0.6000 | **0.6000** | **2,145.6** (`0.0138`) |
| `fixed_workflow` | `BinaryRubricJudge` | **0.7333** | 0.8000 | **0.7333 / 0.6889** | **0.6667** | **2,145.6** (`0.0138`) |
| `agentic_rag` | Deterministic Gate | 0.4000 | 0.6000 | 0.2667 / 0.2889 | 0.2667 | 13,022.3 (`0.1898`) |
| `agentic_rag` | `BinaryRubricJudge` | 0.7333 | **0.9333** | 0.6000 / 0.6222 | 0.6000 | 13,022.3 (`0.1898`) |

- 新增 `scripts/trace_to_regression.py`：支持读取评测报告 JSON 与运行 trace JSONL，按 7 类失败分类（`retrieval_miss`、`numeric_mismatch`、`evidence_unsupported`、`refusal_format`、`semantic_contradiction`、`prompt_injection`、`other`）输出汇总并脱敏导出回归候选集。

---

## 诚实说明：当前取舍与已知限制

1. **严格门禁的误伤与拦截权衡**：Dev 58 题中 9 题被拦截（`15.5%`），Held-out 24 题中 9 题被拦截（`37.5%`）；词面规则门禁宁可拦截也不放行无出处数字，但也会把带非检索参考片段的合规拒答判为 `evidence_not_supporting`。
2. **证据完整性与数据篡改边界**：`Evidence Gate` 校验的是“回答是否忠于检索上下文”，无法识别检索文本本身被注入的逼真假表格（`table_numeric_tampering`）；`numeric_risk_lookup` 工具目前对接本地模拟台账（`mock_risk_tool.py`），非真实行情/仓位数据库。
3. **重排收益与召回边界**：58 题全量中 `retrieval_rerank_uplift = -0.069`，远程重排在部分法规原文段落上并不总比 RRF 更优；`retrieval_recall_at_5` 在 Dev 为 `0.707`、Held-out 域内为 `0.650`。
4. **评测与工程边界**：离线回归使用 `EMBEDDINGS_PROVIDER=hash`，只验证代码契约与门禁逻辑，不代表真实语义检索精度。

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

# 启动 API，前端单独运行，端口与统一工作台的开发代理一致
RISK_FRONTEND_ORIGIN=http://127.0.0.1:5173 python -m uvicorn riskagent_agenticrag.api.server:app --host 127.0.0.1 --port 8001

# 离线契约回归（不依赖外部 API Key，使用 hash embeddings）
bash scripts/run_offline_regression.sh

# 单元测试（注：本地 .env 若配置了 RISKAGENT_RERANKER_MODEL 会覆盖工厂默认回退测试）
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest tests/unit/ -q

# 全量评测（需有效 LLM 与 Embedding API Key）
python -m riskagent_agenticrag.evaluation.run --label local_eval --enable-citation-judge --include-latency --include-cost --with-gate
```

### 4. API 端点一览

- 工作台和多轮证据页由 [RiskAgent-FrontEnd](https://github.com/Zheng-Chuan/RiskAgent-FrontEnd) 统一构建。在前端目录执行 `npm run dev` 后打开 `/ask` 或 `/tools/agentic/`。
- `GET /` 返回 307，转到 `/tools/agentic/`。默认使用同源网关，可用 `RISK_FRONTEND_ORIGIN` 指向独立的前端服务。先更新前端再切换 API，避免旧入口暂时失效。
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
  api/                   # FastAPI 路由和请求响应模型
  orchestration/         # LangGraph 状态机、节点与 Trace 收集
  rag/                   # 分块、混合检索、查询路由、CRAG、SEAL-RAG
  indexing/              # 增量索引与 Milvus Lite 存储
  validators/            # Refusal / Evidence / Numeric 确定性门禁
  agents/                # 可选 Agentic Runner 与 6 个检索/风控工具
  evaluation/            # 检索、忠实度、领域一致性与阈值门禁评测
deploy/k8s/              # k3s risk-rag 部署清单与 Traefik Ingress
tests/data/              # 58 题 Dev、24 题 Held-out、45 题金标校准与 45 题 Red-Team 数据集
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
