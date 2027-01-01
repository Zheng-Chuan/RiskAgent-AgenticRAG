# AgenticRAG

面向金融风控与监管问题的检索问答服务。系统保留原问，同时使用改写补充候选，交付前检查引文、数字与结论是否一致。

**2027-01-01 维护**　[引用标识、数值事实和工单权限](docs/retrieval.md#maintenance-20270101)。概念咨询走知识检索，真实调查需要工单。只有能唯一绑定到当前证据的引用标识才能从事实中分离。

[安装、建索引与 API](docs/running.md) · [检索流程](docs/retrieval.md) · [文档索引](docs/README.md)

## 从问题追到原文

问“这条限额适用于哪个交易台”时，命中含有相同数字的段落还不够。需要核对适用对象、条件和原文出处。证据不足时，服务不应交付未经核验的草稿。

| 步骤 | 从这里读 |
|---|---|
| 接收单次提问和多轮对话 | [HTTP 接口](src/riskagent_agenticrag/api/server.py) → [问答入口](src/riskagent_agenticrag/app.py) |
| 合并原问和改写候选 | [检索编排](src/riskagent_agenticrag/orchestration/nodes.py) → [证据选择](src/riskagent_agenticrag/rag/evidence_plan.py) |
| 核实回答 | [校验器](src/riskagent_agenticrag/validators/) · [对外结果测试](tests/unit/test_public_result.py) |

[交易台和对冲核查](docs/desk.md)与[行情、估值和保证金补证](docs/desk.md#market-session)使用宿主绑定的受信数据源。普通知识问答不能自行查询指定账户或办理业务。

## 本地检查

按[安装步骤](docs/running.md)装好开发依赖后，在仓库根目录运行以下测试。

```sh
python -m pytest -q tests/unit/test_turn_isolation.py tests/unit/test_public_result.py
```

## 怎样读历史成绩

第 23 轮开发集主证据前五命中 56/58，逐句支撑 78/80。前者按问题统计，后者按待核句子统计。等价改写试验使用单独的样本。

[开发集分组与证据对照](docs/baselines.md#dev-families) · [早期对照](docs/baselines.md) · [v0.17.0 发布记录](docs/releases/v0.17.0.md) · [GitHub Release](https://github.com/Zheng-Chuan/RiskAgent-AgenticRAG/releases/tag/v0.17.0)
