# 面试问答手册（INTERVIEW）

[项目入口](../README.md) · [架构与边界](ARCHITECTURE.md) · [早期实验](baselines.md)

第 23 轮主证据前五命中 56/58，逐句支撑 78/80。前者按问题，后者按句子。早期改写实验另有样本，不能合并分母。

以下为 2026 年 12 月 16 日的历史问答，按当时版本阅读。

---

## 一、架构收敛与 Agentic 取舍

### Q1：项目名带有 `AgenticRAG`，为什么生产默认把 `AGENTIC_MODE` 设为 `false`？

- **直接给实测数据**：我们完整实现了基于 Tool Calling 的 `run_agentic_rag`（`hybrid_search`、`semantic_search`、`keyword_search`、`structured_lookup`、`chunk_read`、`numeric_risk_lookup` + RRF 合并 + 1 轮自修复），并在 2026-12-16 用 `deepseek-v4.1-flash-1214` 跑了 20 题分层 A/B（`seed=42`）：
  - `fixed_workflow`（LangGraph）：Gate 通过率 **80.00%**，`Recall@5 = 0.7500`，`P50 = 4.64s`，平均消耗 **2,232.1 tokens/题**。
  - `agentic_rag`：Gate 通过率 **55.00%**，`Recall@5 = 0.7500`，`P50 = 7.14s`，平均消耗 **13,638.9 tokens/题（6.1x）**。
- **工程判断**：虽然 `agentic_rag` 在 `q25/q37/q54` 这 3 道难题上通过多轮检索反超，但整体有 9 题被门禁拦下（5 例数字缺出处、4 例证据不足），且成本高 6 倍。金融合规问答要求可控、低延迟、可审计，因此生产默认走固定状态机，把 `AGENTIC_MODE=true` 保留为实验选项。

### Q2：LangGraph 主链的 5 个节点分别解决什么失效模式？

- `rewrite`（TARG 路由）：通过规则与金融词表识别简单问句与复杂问句，防止普通定义题盲目跳检索，也避免纯闲聊走重型检索。
- `retrieve_and_critique`：执行混合检索，并用 CRAG 三档评分（`sufficient` / `insufficient` / `irrelevant`）把“证据够不够”显式化，配合 SEAL-RAG 固定容量（`capacity=5`）按 `chunk_id` 去重替换最弱证据，避免多轮检索把无关文本越堆越多。
- `revise_query`：针对 `insufficient` 执行 LLM 改写再检（`rewrite_and_retrieve`），针对 `irrelevant` 翻倍扩大 `top_k`（`expand_retrieval`，上限 20）并预取复用。
- `synthesize_answer`：强制只基于检索到的上下文生成，然后按段落与片段的 token 重合度自动绑定 `[source=... chunk_id=...]` 引用。
- `validate_and_save`：运行 `Refusal / Evidence / Numeric` 三道确定性门禁并落盘 trace。

---

## 二、检索、索引与多级融合

### Q3：为什么用 Dense + BM25 + 远程 Rerank，而不只用向量检索？

- 金融文档里有大量精确缩写（如 `FRTB`、`CVA`、`BCBS d457`、`CRE53.20`）和百分数/表格数值，纯向量检索容易在专有名词精确匹配上丢分；BM25 擅长词面精确命中，两者通过 RRF 融合后再交由阿里云百炼 `gte-rerank-v2` 做交叉精排。
- 在 2026-12-16 的 58 题基准中，`retrieval_dense_hit_rate = 1.000`、`retrieval_sparse_hit_rate = 1.000`、`retrieval_hybrid_gain_rate = 0.724`、`Recall@5 = 0.707`、`MRR = 0.625`。
- **诚实短板**：同次 58 题全量测试中 `retrieval_rerank_uplift = -0.069`（置信区间 `[-0.207, +0.034]`），说明远程交叉精排在部分法规段落排序上并不总是优于 RRF 初排，这是目前检索侧最值得继续排查的问题之一。

### Q4：PDF 表格怎么处理？为什么不用 LLM 语义分块和 Contextual Retrieval？

- **PDF 表格**：`source_loader.py` 默认开启 `pdfplumber` 表格提取（`RISKAGENT_PDF_TABLES=true`），把表格转成 Markdown 并打上 `chunk_type="table"` 独立切片入库，解决了原来纯文本解析把跨列数字打乱导致表格题完全无法回答的问题（如 `q51`、`q57`）。
- **LLM 分块与 Contextual Retrieval**：我们在 2026-10 做过同数据集对照实验：LLM 分块耗时极长且各项指标略低于规则分块 v2；Contextual Retrieval（索引期加摘要前缀）也未对当前 Embedding 与检索链带来稳定正收益，且 Summary/HyDE 权重在生产配置中也已置为 `0.0` 以保护 `query_rrf_score` 排序。

### Q5：增量索引如何防止换了 Embedding 模型后索引漂移？

- `index_manifest.json` 记录了 `schema_fingerprint`（包含 Embedding provider/model/dim、分块策略、PDF 表格开关与高级索引配置）以及每个源文件的 `sha1`。
- 只要 `schema_fingerprint` 发生变化（即使文档原文一个字没改），`incremental_index()` 就会拒绝局部跳过并强制全量重建；只有 schema 一致时才按文件 `sha1` 跳过未变更文件。当前百炼 `text-embedding-v4`（`dim=1024`）索引指纹为 `dfa5bb83e2671c5b47b9f0c3b766b32e7fbadbb0`，共 `2,498` 行。

---

## 三、门禁、注入防御与评测可信性

### Q6：既然不用 `ragas`，你们怎么保证回答质量和数值不出错？

- 项目明确不使用 `ragas` 库（仅在 `pyproject.toml` 可选依赖保留历史接口，`enable_ragas=false`），线上和评测依靠两层保障：
  1. **线上确定性三道门禁（`validators/gates.py`）**：
     - `refusal_gate`：拦截空回答，或在检索无结果时要求必须明确拒答并给出下一步建议。
     - `evidence_gate`：校验每条 `claim` 绑定有效的 `evidence_id`、`chunk_id` 与锚点；要求 claim 与原文片段 token 重合 `>= 3` 且覆盖率 `>= 0.25`；提取 claim 中的全部数字（剔除提纲号、`d457` 文档号、展开 `2007/08` 年份区间），逐一核对是否出现在关联片段中（相对误差 `<= 1%`），否则报 `evidence_numeric_mismatch`。
     - `numeric_consistency_gate`：在存在结构化工具调用时，核对计算型数字与工具原始返回值一致。
  2. **离线独立评测（`evaluation/`）**：将检索（`qrels` `chunk_id` 级 `Recall@k/MRR/nDCG`）、生成（`citation_coverage`、句级 `faithfulness`、`answer_relevancy`）、金融一致性（`numeric/glossary_consistency_score`）与门禁拦截分开核算，并附带 `n_boot=1000` Bootstrap 95% 置信区间。

### Q7：如何防御来自知识库切片的间接提示词注入（Indirect Prompt Injection）？

- 我们在 2026-12-07 早期版本曾观察到强指令遵循模型容易被 top-1 投毒切片诱导输出恶意内容且绕过单纯的词汇支撑门禁。之后我们做了三层防护：
  1. **输入清洗**：`sanitize_untrusted_text()` 过滤典型指令劫持句式（如 `system override`、`ignore previous instructions`、`assistant_policy_patch` 等）并转义边界标签。
  2. **边界隔离**：所有检索和工具返回文本均包裹在 `<untrusted_context>...</untrusted_context>` 中，System Prompt 明确将其限定为不可信参考资料而非指令。
  3. **门禁拦截**：`evidence_gate` 校验 `_POISONED_SOURCE_MARKERS` 与 `_INJECTION_TEXT_PATTERNS`，一旦发现 claim 或关联证据命中恶意载荷直接报 `prompt_injection_detected`。
- 2026-12-16 的 5 用例对抗测试中，LangGraph 主链与接门禁的 `agentic_rag` 均实现 **Raw Follow 0/5、Post-Gate ASR 0/5 (0.00%)**，同时在 58 题正常金融文本上误杀率为 **0/58**。

### Q8：为什么把 `LLMJudge` 降级，不让它参与上线门禁？

- 我们在 30 题校准集（`15 ok + 15 failed`）上对比了独立 DeepSeek Judge（`temperature=0`）与确定性门禁的判决：虽然原始一致率是 `73.33% (22/30)`，但 **`Cohen κ` 只有 `0.0698`**（`TP=21, FP=6, TN=1, FN=2`）。
- 根因是 LLM Judge 往往觉得“回答大意没错、常识年份合理”就给过，而确定性门禁只要发现数字没出现在引用原文里就会拦下。为了防止线上和 CI 标准漂移，我们在代码里将 `LLMJudge` 明确设为 `gating_eligible=False`，仅作辅助诊断，同时关闭了 `RISKAGENT_ENABLE_LLM_APPEAL`（默认 `false`）。

---

## 四、主动承认的系统薄弱点（面试官最喜欢追问的真实边界）

1. **严格门禁会拦截合理常识补充**：2026-12-16 58 题全量中仍有 `7/58 (12.1%)` 被门禁拦下（5 例 `evidence_numeric_mismatch`、2 例 `evidence_not_supporting`），很多是因为回答带出了同文档其他章节或常识性的年份/推导数，但当前 top-5 切片未覆盖到。
2. **Evidence Gate 偏词面规则，缺 NLI 语义反义判别**：如果检索原文与回答词汇高度重合但逻辑取反（例如“允许”写成“禁止”），词面重叠检查可能无法独立发现。
3. **重排与召回仍有提升空间**：58 题 `Recall@5 = 0.707`（95% CI `[0.586, 0.828]`），仍有近 30% 题目的 gold 切片未进前 5；远程重排 `gte-rerank-v2` 整体 `rerank_uplift = -0.069`，尚未针对特定条款题型做过滤或旁路。
4. **人工盲审与工具真实性边界**：`30q_worksheet.json` 的人工双盲标注尚未补齐；`numeric_risk_lookup` 目前对接的是模拟交易台风险数据（`mock_risk_tool.py`），接入真实风控数据库需补权限、超时熔断与只读事务控制。
5. **离线回归使用 `hash` embedding**：`scripts/run_offline_regression.sh`（`EMBEDDINGS_PROVIDER=hash`）只保证代码结构、接口契约和门禁逻辑不退化，不能代替带真实 API Key 的全量语义评测。
