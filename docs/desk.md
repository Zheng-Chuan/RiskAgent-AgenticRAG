# 绑定交易台与对冲工单

[AgenticRAG 首页](../README.md) · [文档索引](README.md)

以下示例需要宿主提供受信的工单和数据来源。默认问答服务不会自行取得这些权限。

## 怎样避免串单

宿主分派决定本次能读哪张工单。普通解释与复核入口共用[范围判断](../src/riskagent_agenticrag/tools/_review_scope.py)。例如已绑定 C1 和报告 P2，改问工单 12345、abc、其他中文交易台或初报 P1 时停止交付，不回退到 C1。相同格式的标识若与分派完全相符则可以核对。遇到歧义先澄清，跨工单或查历史需另行取得授权。详见[正反例](../tests/unit/test_review_scope.py)。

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

<a id="market-session"></a>
## 第 36 轮 · 为什么已经拿到报价还要再读一次？

调查开始时看到的行情，交付前可能已经更正。先前尚未到达的前台估值也可能在此时发布。宿主为每笔工单新建一个 [MarketSession](../src/riskagent_agenticrag/tools/market.py)，绑定交易台、交易号、工单号、带时区的核查时点、报告币种、调查类型和模拟标识。当前报告币种限定为 USD。

| 调查类型 | 先取 | 后续可按需查询 | 来源约束 |
|---|---|---|---|
| 行情异常 | `report` | 持仓 `positions`、报价 `quote`、同级报价 `peer`、汇率 `fx` | 两份报价须来自不同的受信发布者 |
| 估值差异 | `report` | 前台 `front`、风控 `risk`、合约 `terms` | 前台和风控须来自不同的受信发布者 |
| 保证金争议 | `report` | 协议 `agreement`、逐笔估值 `portfolio`、到账回执 `collateral`、对方账本 `ledger` | 五份材料分别绑定不同的发布者 |

保证金调查仅接受合成 USD 工单。`trade_id` 在这里标识净额结算组，交付前逐份复读，连原先缺失的协议也要复查。到账回执和对手方入账分别取证，避免用同一个来源证明双方已经对账。宿主另行申请审批时重新开会话，旧答复不能充当审批依据。

```python
from riskagent_agenticrag.tools.market import MarketSession

session = MarketSession(scope=scope, read=source, publishers=publishers)
report = session.fetch("report")
# 宿主根据核查结果决定下一步，逐项调用 session.fetch(topic)
session.recheck()
```

`source` 是宿主绑定的 RiskData 读者，负责原文摘要、发布状态与读取权限。宿主提供当前调查类型的全部发布者映射。会话只收主题名，逐份核对范围、来源文件名、发布者、正整数版本和摘要格式。发布时间是否过旧、汇率是否一致、重算能解释多少差额，交给业务规则核实。

只有未发布时才返回 `None`。无权读取、来源错绑和重复取证会终止会话。交付前重新读取每个已查询的主题，包括原来缺失的材料。任何变化均阻止本次交付，重新调查须再次授权。复查逐项进行，不能保证多个来源的跨库事务一致性。

这是受信宿主调用的只读接口。默认 HTTP 问答不会按用户文字选择账户、发布者或来源。用 `python -m pytest -q tests/unit/test_market.py` 核对临时撤权、交付前修订、跨台串单和缺证补齐。
