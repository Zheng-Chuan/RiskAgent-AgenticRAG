# 配置、索引与本地运行

[AgenticRAG 首页](../README.md) · [文档索引](README.md)

命令从仓库根目录执行。涉及模型调用或重建索引的命令单独按需执行。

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
