"""Embeddings -- Embedding 模型加载与缓存.

支持三种 provider:
- openai: 远程调用 OpenAI 兼容 API (如硅基流动), 不需要 torch (默认)
- hf: 本地 HuggingFace 模型, 需要 sentence-transformers + torch (可选安装)
- hash: 离线确定性 hash embedding, 用于回归测试
"""

from __future__ import annotations

import importlib
import os
import pathlib
import re
import warnings
from hashlib import sha256
from math import sqrt

from langchain_core.embeddings import Embeddings

from riskagent_agenticrag.config.settings import settings


def _ensure_project_hf_cache_env() -> None:
    """将 HuggingFace 缓存固定到项目目录, 便于预下载与可复现."""
    base = settings.paths.hf_cache_dir
    base.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(base))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(base / "hub"))
    os.environ.setdefault("HF_HUB_CACHE", str(base / "hub"))
    os.environ.setdefault("TRANSFORMERS_CACHE", str(base / "transformers"))
    os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(base / "sentence_transformers"))


def _local_embeddings_dir(model_name: str) -> pathlib.Path:
    """将模型名映射为稳定目录名, 便于提交到仓库."""
    safe = model_name.replace("/", "__")
    return settings.paths.models_dir / "embeddings" / safe


class HashEmbeddings(Embeddings):
    """离线回归使用的确定性 embeddings."""

    def __init__(self, dimension: int = 64) -> None:
        self._dimension = int(dimension)

    def _embed_text(self, text: str) -> list[float]:
        vec = [0.0] * self._dimension
        tokens = re.findall(r"\w+|[^\w\s]", str(text or "").lower())
        if not tokens:
            tokens = [""]
        # 中文注释: 用稳定哈希把 token 投影到固定维度 向量可复现且完全离线.
        for token in tokens:
            digest = sha256(token.encode("utf-8")).digest()
            for idx in range(self._dimension):
                raw = digest[idx % len(digest)]
                sign = 1.0 if digest[(idx + 7) % len(digest)] % 2 == 0 else -1.0
                vec[idx] += sign * (raw / 255.0)
        norm = sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_text(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_text(text)


def _build_openai_embeddings() -> Embeddings:
    """构建 OpenAI 兼容的远程 Embeddings 实例."""
    from langchain_openai import OpenAIEmbeddings

    api_key = settings.embeddings.api_key
    if not api_key:
        raise RuntimeError(
            "Embeddings provider=openai 需要设置 OPENROUTER_API_KEY 环境变量"
        )

    base_url = settings.embeddings.base_url
    kwargs: dict[str, object] = {
        "model": settings.embeddings.model_name,
        "api_key": api_key.get_secret_value(),
        "base_url": base_url,
        # 关键修复: 关闭 tiktoken 本地预分词, 避免把 OpenAI token ID 数组发给非 OpenAI 词表模型
        "check_embedding_ctx_length": False,
    }
    # 阿里云百炼 text-embedding-v3/v4 单次请求严格限制 batch <= 10
    if "dashscope.aliyuncs.com" in str(base_url or "").lower():
        kwargs["chunk_size"] = 10
        kwargs["max_retries"] = 5
    return OpenAIEmbeddings(**kwargs)


def _build_hf_embeddings() -> Embeddings:
    """构建 HuggingFace Embeddings 实例.

    需要 sentence-transformers + torch (可选安装).
    优先使用 langchain_huggingface, 回退到 langchain_community.
    """
    model_name = settings.embeddings.model_name
    _ensure_project_hf_cache_env()

    # 强制离线模式, 避免 HuggingFace 网络请求
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_DATASETS_OFFLINE"] = "1"

    local_dir = _local_embeddings_dir(model_name)
    resolved_model = str(local_dir) if local_dir.exists() else model_name

    # langchain_huggingface 内部会触发 pydantic_v1 弃用警告, 这里统一抑制
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*pydantic_v1.*")
        warnings.filterwarnings("ignore", message=".*class-validator.*")
        warnings.filterwarnings("ignore", message=".*LangChainDeprecationWarning.*")
        try:
            mod = importlib.import_module("langchain_huggingface")
            HFEmbeddings = mod.HuggingFaceEmbeddings
        except Exception:
            from langchain_community.embeddings import HuggingFaceEmbeddings as HFEmbeddings

        return HFEmbeddings(
            model_name=resolved_model,
            model_kwargs={"local_files_only": True, "trust_remote_code": True},
        )


def build_embeddings() -> Embeddings:
    """构建 Embeddings 实例.

    根据 settings.embeddings.provider 选择:
    - openai: 远程调用 OpenAI 兼容 API (默认, 不需要 torch)
    - hf: 本地 HuggingFace 模型 (需要 torch + sentence-transformers)
    - hash: 离线确定性 hash embedding (用于回归测试)
    """
    provider = str(settings.embeddings.provider or "openai").lower().strip()

    if provider == "hash":
        return HashEmbeddings()
    if provider == "openai":
        return _build_openai_embeddings()
    if provider == "hf":
        return _build_hf_embeddings()
    raise RuntimeError(f"Unsupported embeddings provider: {provider}")


def preload_embeddings_model() -> dict[str, str]:
    """预加载 embeddings 模型, 返回模型名与缓存路径.

    对于 openai provider, 只做一次 warmup 调用.
    对于 hf provider, 预下载模型到项目目录.
    """
    model_name = settings.embeddings.model_name
    provider = str(settings.embeddings.provider or "openai").lower().strip()

    if provider == "hf":
        _ensure_project_hf_cache_env()

    try:
        build_embeddings().embed_query("warmup")
    except Exception:
        pass

    return {"model": model_name, "provider": provider}


def export_embeddings_model_to_repo_dir() -> dict[str, str]:
    """将 HF 模型导出为稳定目录结构, 用于提交到仓库.

    仅适用于 hf provider.
    """
    model_name = settings.embeddings.model_name
    _ensure_project_hf_cache_env()
    target_dir = _local_embeddings_dir(model_name)
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    try:
        from sentence_transformers import SentenceTransformer
    except Exception as e:
        raise RuntimeError("Export requires sentence_transformers installed") from e
    SentenceTransformer(model_name).save(str(target_dir))
    return {"model": model_name, "export_dir": str(target_dir)}
