# AgenticRAG 文档索引

[项目首页](../README.md) · [v0.17.0 发布记录](releases/v0.17.0.md)

**2027-01-01 维护**　[引用标识、数值事实和工单权限](retrieval.md#maintenance-20270101)。概念咨询走知识检索，真实调查需要工单。只有能唯一绑定到当前证据的引用标识才能从事实中分离。

## 这次回答引用的是哪一轮的资料？

先看[检索与证据](retrieval.md)，再查[工单绑定](desk.md)。对话历史可用于理解追问，当前证据和权限仍从本次任务取得。

**第 34 轮后维护记录**　[两个 HTTP 入口](../src/riskagent_agenticrag/api/server.py)共用返回值、异常和指标处理。单轮问答继续不传历史，多轮只保留末次用户提问之前已配对的对话。

本地定向检查前后均为 82 项通过。按用例逐项核对，结果相同。[API 测试](../tests/unit/test_api_server.py) · [轮次隔离](../tests/unit/test_turn_isolation.py)。本次未重测开发集。

## 专题指南

- [配置、索引与本地运行](running.md)
- [检索流程与证据校验](retrieval.md)
- [绑定交易台与对冲工单](desk.md) · [行情与估值的交付前复核](desk.md#market-session)
- [第 35 轮开发集分组与证据对照](baselines.md#dev-families) · [早期评测记录](baselines.md)
- [历史实验报告目录](evaluations/)

## 进一步阅读

- [系统架构说明](ARCHITECTURE.md) — LangGraph 主链、混合检索、三道门禁、Agentic 模式与 k3s 部署结构
- [产品需求文档 (PRD)](PRD.md) — 定位边界、核心场景、功能需求与准入标准
- [项目方向与取舍](STRATEGY.md) — 工程演进判断、做与不做的边界
- [评测结果台账](evaluations/EVALUATION_LOG.md) — 2026-12-16 基准与历次实验记录
- [技术决策记录 (ADR/RFC)](decisions/) — 统一检索、证据优先、评测门禁与历次方案决策
- [简历表述参考](RESUME.md) — 经实测数据核实的对外项目介绍口径
- [面试问答手册](INTERVIEW.md) — 高频技术追问、系统短板与应对说明
