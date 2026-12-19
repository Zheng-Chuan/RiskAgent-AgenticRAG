"""FastAPI 服务 -- /v1/ask, /v1/chat 端点与 Prometheus 指标."""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import ValidationError
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from riskagent_agenticrag.api.schemas import (
    ApiError,
    AskRequest,
    AskResponse,
    ChatRequest,
    HealthResponse,
    ReadyResponse,
)
from riskagent_agenticrag.app import RiskAgentSystem, public_result
from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.constants import (
    DEFAULT_API_HOST,
    DEFAULT_API_PORT,
    HTTP_401_UNAUTHORIZED,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_503_SERVICE_UNAVAILABLE,
)
from riskagent_agenticrag.exceptions import AuthenticationError
from riskagent_agenticrag.indexing.indexer import MANIFEST_FILENAME
from riskagent_agenticrag.indexing.milvus_store import build_milvus_client
from riskagent_agenticrag.llm.token_tracker import get_token_tracker
from riskagent_agenticrag.rag.embeddings import build_embeddings

# ---- Prometheus 指标 ----
# 使用 try/except 避免模块被多次导入时重复注册
try:
    _REQ_TOTAL = Counter("riskagent_http_requests_total", "Total HTTP requests", ["path", "method", "status"])
    _REQ_LAT_MS = Histogram("riskagent_http_request_latency_ms", "HTTP request latency ms", ["path", "method"])
except ValueError:
    from prometheus_client import REGISTRY
    _REQ_TOTAL = REGISTRY._names_to_collectors["riskagent_http_requests_total"]
    _REQ_LAT_MS = REGISTRY._names_to_collectors["riskagent_http_request_latency_ms"]

# ---- 速率限制 ----
def _client_ip(request: Request) -> str:
    """Extract client IP behind proxy headers (X-Forwarded-For / X-Real-IP), fallback to peer IP."""
    xff = request.headers.get("x-forwarded-for")
    if xff:
        first_ip = xff.split(",")[0].strip()
        if first_ip:
            return first_ip
    x_real = request.headers.get("x-real-ip")
    if x_real:
        real_ip = x_real.strip()
        if real_ip:
            return real_ip
    return get_remote_address(request)


limiter = Limiter(key_func=_client_ip, enabled=bool(settings.rate_limit.enabled))

# ---- 认证 ----
security = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------------------
# 认证 & 错误处理
# ---------------------------------------------------------------------------

def _expected_api_key() -> str:
    # 中文注释: 优先兼容运行时环境变量 让测试和旧部署方式都能生效.
    for env_name in ("API_KEY_SECRET", "RISKAGENT_API_KEY"):
        value = str(os.getenv(env_name, "")).strip()
        if value:
            return value
    return settings.api_auth.secret.get_secret_value()


def _require_api_key(
    x_api_key: str | None = None,
    authorization: HTTPAuthorizationCredentials | None = None,
) -> None:
    """验证 API Key."""
    if not settings.api_auth.enabled:
        return

    expected = _expected_api_key()
    if not expected:
        return

    provided = ""
    if x_api_key:
        provided = str(x_api_key).strip()
    if not provided and authorization:
        provided = str(authorization.credentials).strip()

    if provided != expected:
        raise AuthenticationError("Invalid API key")


async def auth_dep(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: HTTPAuthorizationCredentials | None = Depends(security),
) -> None:
    """认证依赖注入."""
    try:
        _require_api_key(x_api_key, authorization)
    except AuthenticationError as e:
        raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
        ) from e


def _error_from_exc(exc: Exception) -> ApiError:
    """从异常构造错误响应."""
    msg = str(exc)
    if "Missing LLM API key" in msg:
        return ApiError(error_code="llm_missing_key", message="Model configuration unavailable", retryable=False)
    if "Index not found" in msg or "Index not ready" in msg:
        return ApiError(error_code="index_not_ready", message="Index unavailable", retryable=False)
    if "Ollama call failed" in msg:
        return ApiError(error_code="llm_unreachable", message="Model unavailable", retryable=True)
    return ApiError(error_code="internal_error", message="Request failed", retryable=True)


def _error_from_http(*, code: int, detail: Any) -> ApiError:
    """从 HTTP 状态码构造错误响应."""
    if code == HTTP_401_UNAUTHORIZED:
        return ApiError(error_code="unauthorized", message=str(detail), retryable=False)
    if code == status.HTTP_422_UNPROCESSABLE_ENTITY:
        return ApiError(error_code="invalid_request", message="invalid request", retryable=False, details={"detail": detail})
    if code == HTTP_503_SERVICE_UNAVAILABLE:
        return ApiError(error_code="not_ready", message="service not ready", retryable=True, details={"detail": detail})
    if code == HTTP_429_TOO_MANY_REQUESTS:
        return ApiError(error_code="rate_limit_exceeded", message="Rate limit exceeded", retryable=True)
    return ApiError(error_code="http_error", message=str(detail), retryable=False, details={"status_code": code})


# ---------------------------------------------------------------------------
# 响应构造 (统一复用)
# ---------------------------------------------------------------------------

_REFUSAL_FAILURE_CATEGORIES = {
    "refusal_incomplete",
    "retrieval_empty",
    "no_evidence",
    "refusal_unclear",
}
_EVIDENCE_FAILURE_CATEGORIES = {
    "evidence_incomplete",
    "evidence_missing",
    "evidence_not_found",
    "evidence_not_supporting",
    "evidence_numeric_mismatch",
}
_NUMERIC_FAILURE_CATEGORIES = {
    "numeric_stated_without_evidence",
    "numeric_calculated_mismatch",
}


def _derive_gate_status(status_val: str, failure_reason: Any) -> dict[str, str]:
    """Derive deterministic three-gate outcomes from status and failure_reason."""
    if isinstance(failure_reason, dict):
        cat = str(failure_reason.get("category") or "").strip().lower()
        if cat in _REFUSAL_FAILURE_CATEGORIES:
            return {"refusal": "fail", "evidence": "skipped", "numeric": "skipped"}
        if cat in _EVIDENCE_FAILURE_CATEGORIES or cat.startswith("evidence_"):
            return {"refusal": "pass", "evidence": "fail", "numeric": "skipped"}
        if cat in _NUMERIC_FAILURE_CATEGORIES or cat.startswith("numeric_"):
            return {"refusal": "pass", "evidence": "pass", "numeric": "fail"}
        return {"refusal": "fail", "evidence": "skipped", "numeric": "skipped"}
    if str(status_val or "").strip().lower() == "error":
        return {"refusal": "fail", "evidence": "skipped", "numeric": "skipped"}
    return {"refusal": "pass", "evidence": "pass", "numeric": "pass"}


def _make_response(
    *,
    request_id: str,
    out: dict[str, Any],
    latency_ms: float | None = None,
) -> AskResponse:
    out = public_result(out) if out else {}
    status_val = str(out.get("status") or "ok")
    failure_reason = out.get("failure_reason")
    debug = dict(out.get("debug") or {})
    if latency_ms is not None:
        debug["latency_ms"] = round(max(0.0, float(latency_ms)), 2)
    if "token_usage" not in debug and out.get("total_token_usage") is not None:
        debug["token_usage"] = out.get("total_token_usage")
    debug.setdefault("gates", _derive_gate_status(status_val, failure_reason))
    return AskResponse(
        request_id=request_id,
        status=status_val,
        answer=str(out.get("answer") or ""),
        citations=list(out.get("citations") or []),
        claims=list(out.get("claims") or []),
        evidence_set=list(out.get("evidence_set") or []),
        decision_log=list(out.get("decision_log") or []),
        failure_reason=failure_reason,
        debug=debug,
        error=None,
    )


_EMPTY_ASK = dict(
    status="error", answer="", citations=[], claims=[], evidence_set=[],
    decision_log=[], failure_reason=None, debug={},
)


def _make_error_response(*, request_id: str, error: ApiError) -> AskResponse:
    return AskResponse(request_id=request_id, **_EMPTY_ASK, error=error)


# ---------------------------------------------------------------------------
# 请求日志 & 指标 (v1_ask / v1_chat 共用)
# ---------------------------------------------------------------------------

def _record_metrics(
    path: str,
    method: str,
    code: int,
    start_ms: float,
    request_id: str,
    out: dict[str, Any] | None,
) -> None:
    """记录 Prometheus 指标并打印结构化日志."""
    dur = time.time() * 1000.0 - start_ms
    _REQ_TOTAL.labels(path=path, method=method, status=str(code)).inc()
    _REQ_LAT_MS.labels(path=path, method=method).observe(dur)
    try:
        debug = public_result(out).get("debug") or {} if isinstance(out, dict) else {}
        rv = debug.get("retriever_version") or {}
        log = {
            "request_id": request_id,
            "run_id": str(debug.get("run_id") or ""),
            "model_id": str(debug.get("model_id") or ""),
            "prompt_version": str(debug.get("prompt_version") or ""),
            "retriever_version": dict(rv) if isinstance(rv, dict) else {},
            "path": path,
            "method": method,
            "status_code": code,
            "latency_ms": round(dur, 2),
        }
        print(json.dumps(log, ensure_ascii=False))
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 就绪探针
# ---------------------------------------------------------------------------

def _get_existing_milvus_client(persist_dir: Path) -> Any | None:
    """Reuse an active MilvusClient held by system._retriever to avoid Milvus Lite lock contention."""
    retriever = getattr(system, "_retriever", None)
    retriever_dir = getattr(system, "_retriever_persist_dir", None)
    if retriever is None or retriever_dir != persist_dir:
        return None
    cur = retriever
    for _ in range(6):
        if cur is None:
            break
        dense = getattr(cur, "dense_retriever", None)
        if dense is not None and getattr(dense, "_client", None) is not None:
            return dense._client
        client = getattr(cur, "_client", None)
        if client is not None:
            return client
        cur = getattr(cur, "base_retriever", None)
    return None


def _ready_details() -> tuple[bool, dict[str, Any]]:
    details: dict[str, Any] = {}
    persist_dir = settings.paths.milvus_lite_dir
    manifest_ok = bool(persist_dir.exists() and (persist_dir / MANIFEST_FILENAME).exists())
    details["index_manifest"] = {"ok": manifest_ok, "persist_dir": str(persist_dir)}
    details["llm_key"] = {
        "ok": bool(
            settings.llm.api_key
            or settings.llm.openai_api_key
            or os.getenv("LLM_API_KEY")
            or os.getenv("OPENAI_API_KEY")
        )
    }

    emb_ok = False
    try:
        build_embeddings().embed_query("ready_probe")
        emb_ok = True
    except Exception as exc:
        details["embeddings_error"] = str(exc)
    details["embeddings"] = {"ok": emb_ok}

    existing_client = _get_existing_milvus_client(persist_dir)
    temp_client = None
    try:
        client = existing_client
        if client is None:
            temp_client = build_milvus_client(persist_dir=persist_dir)
            client = temp_client
        collections = client.list_collections()
        milvus_ok = True
        details["milvus"] = {
            "ok": True,
            "uri": os.getenv("MILVUS_URI") or str(persist_dir),
            "collections": len(collections) if isinstance(collections, list) else 0,
        }
    except Exception as exc:
        milvus_ok = False
        details["milvus"] = {"ok": False, "error": str(exc)}
    finally:
        if temp_client is not None and hasattr(temp_client, "close"):
            try:
                temp_client.close()
            except Exception:
                pass

    # 检查 Redis 连接（如果启用）
    redis_ok = True
    try:
        from riskagent_agenticrag.cache import get_cache
        cache = get_cache()
        cache.set("health_check", "ok", ttl=10)
        redis_ok = cache.get("health_check") == "ok"
        details["redis"] = {"ok": redis_ok}
    except Exception:
        details["redis"] = {"ok": False, "error": "Redis not available"}
        redis_ok = False

    ok = bool(manifest_ok and details["llm_key"]["ok"] and emb_ok and milvus_ok)
    return ok, details


# ---------------------------------------------------------------------------
# FastAPI 应用 & 路由
# ---------------------------------------------------------------------------

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

system = RiskAgentSystem()
app = FastAPI(title="RiskAgent API", version="v1")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# 注册速率限制
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    if str(request.url.path).startswith("/v1/"):
        body = _make_error_response(
            request_id=str(uuid.uuid4()),
            error=_error_from_http(code=int(exc.status_code), detail=exc.detail),
        )
        return JSONResponse(status_code=int(exc.status_code), content=body.model_dump())
    return JSONResponse(status_code=int(exc.status_code), content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
def request_validation_exception_handler(request: Request, exc: RequestValidationError):
    if str(request.url.path).startswith("/v1/"):
        body = _make_error_response(
            request_id=str(uuid.uuid4()),
            error=_error_from_http(code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.errors()),
        )
        return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=body.model_dump())
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": exc.errors()})


@app.get("/", include_in_schema=False)
def spa_index() -> FileResponse:
    """Serve the evidence-chain SPA."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/healthz", response_model=HealthResponse)
def healthz() -> HealthResponse:
    """健康检查端点."""
    return HealthResponse(status="ok")


@app.get("/readyz", response_model=ReadyResponse)
def readyz(response: Response) -> ReadyResponse:
    """就绪检查端点."""
    ok, details = _ready_details()
    if ok:
        return ReadyResponse(status="ready", details=details)
    response.status_code = HTTP_503_SERVICE_UNAVAILABLE
    return ReadyResponse(status="not_ready", details=details)


@app.get("/metrics")
def metrics() -> Response:
    """Prometheus 指标端点."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/v1/llm/usage", dependencies=[Depends(auth_dep)])
async def llm_usage():
    """Get LLM token usage statistics and alert status."""
    tracker = get_token_tracker()
    return tracker.get_usage()


@app.post("/v1/ask", response_model=AskResponse, dependencies=[Depends(auth_dep)])
@limiter.limit(f"{settings.rate_limit.per_minute}/minute")
@limiter.limit(f"{settings.rate_limit.per_hour}/hour")
def v1_ask(request: Request, response: Response, req_body: dict[str, Any] = Body(...)) -> AskResponse:
    """提问端点."""
    try:
        req = AskRequest.model_validate(req_body)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    request_id = req.request_id or str(uuid.uuid4())
    start = time.time() * 1000.0
    out: dict[str, Any] | None = None
    code = 200
    try:
        out = system.chat(
            question=req.question, history=None,
            max_rounds=int(req.max_rounds), request_id=request_id,
        )
        latency_ms = time.time() * 1000.0 - start
        return _make_response(request_id=request_id, out=out, latency_ms=latency_ms)
    except HTTPException:
        raise
    except Exception as exc:
        code = HTTP_500_INTERNAL_SERVER_ERROR
        response.status_code = HTTP_500_INTERNAL_SERVER_ERROR
        return _make_error_response(request_id=request_id, error=_error_from_exc(exc))
    finally:
        _record_metrics("/v1/ask", "POST", code, start, request_id, out)


@app.post("/v1/chat", response_model=AskResponse, dependencies=[Depends(auth_dep)])
@limiter.limit(f"{settings.rate_limit.per_minute}/minute")
@limiter.limit(f"{settings.rate_limit.per_hour}/hour")
def v1_chat(request: Request, response: Response, req_body: dict[str, Any] = Body(...)) -> AskResponse:
    """聊天端点."""
    try:
        req = ChatRequest.model_validate(req_body)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc
    request_id = req.request_id or str(uuid.uuid4())
    start = time.time() * 1000.0
    out: dict[str, Any] | None = None
    code = 200
    try:
        messages = req.messages or []
        user_msgs = [m for m in messages if m.role == "user"]
        if not user_msgs:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="messages must include at least one user message",
            )
        last_user = user_msgs[-1].content
        history_pairs: list[tuple[str, str]] = []
        pending_user: str | None = None
        for m in messages:
            if m.role == "user":
                pending_user = m.content
            elif m.role == "assistant" and pending_user is not None:
                history_pairs.append((pending_user, m.content))
                pending_user = None
        out = system.chat(
            question=last_user, history=history_pairs,
            max_rounds=int(req.max_rounds), request_id=request_id,
        )
        latency_ms = time.time() * 1000.0 - start
        return _make_response(request_id=request_id, out=out, latency_ms=latency_ms)
    except HTTPException:
        raise
    except Exception as exc:
        code = HTTP_500_INTERNAL_SERVER_ERROR
        response.status_code = HTTP_500_INTERNAL_SERVER_ERROR
        return _make_error_response(request_id=request_id, error=_error_from_exc(exc))
    finally:
        _record_metrics("/v1/chat", "POST", code, start, request_id, out)


def main() -> None:
    """启动 API 服务器."""
    import uvicorn
    # 应用包默认无 logging 配置, INFO 级日志 (如 seal_rag 行为日志) 会被 root logger 吞掉.
    # basicConfig 幂等: root 已有 handler 时不生效, 不影响 uvicorn 自身的日志配置.
    logging.basicConfig(
        level=os.getenv("RISKAGENT_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    host = os.getenv("RISKAGENT_API_HOST", DEFAULT_API_HOST)
    port = int(os.getenv("RISKAGENT_API_PORT", str(DEFAULT_API_PORT)))
    uvicorn.run("riskagent_agenticrag.api.server:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
