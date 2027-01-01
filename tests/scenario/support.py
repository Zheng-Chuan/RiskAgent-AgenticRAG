"""Shared setup only. Normal and fault scenarios retain their own switches and inputs."""
import os
import pathlib
import shutil
import socket
import pytest


def reachable(host, port, timeout):
    try:
        with socket.socket() as connection:
            connection.settimeout(timeout)
            return connection.connect_ex((host, port)) == 0
    except Exception:
        return False


skip_no_infra = pytest.mark.skipif(
    not (reachable("127.0.0.1", 19530, 2) and reachable("ark.cn-beijing.volces.com", 443, 3)),
    reason="Docker middleware or LLM not available",
)


def setup_env(persist_dir, corpus_dir, collection_name, *, faults=False):
    values = {
        "EMBEDDINGS_PROVIDER": "hf",
        "RISKAGENT_SELF_RAG": "false" if faults else "true",
        "RISKAGENT_CORPUS_DIR": str(corpus_dir),
        "RISKAGENT_PERSIST_DIR": str(persist_dir),
        "RISKAGENT_ARTIFACTS_DIR": str(persist_dir / "artifacts"),
        "MILVUS_HOST": "127.0.0.1",
        "MILVUS_PORT": "19530",
        "MILVUS_COLLECTION": collection_name,
        "RISKAGENT_ENABLE_LLM_APPEAL": "false",
    }
    keys = list(values)
    if faults:
        keys.extend(["LLM_GOVERNANCE_RATE_LIMIT_TOKENS_PER_MIN", "LLM_GOVERNANCE_TIMEOUT_TOTAL",
                     "API_KEY_ENABLED", "API_KEY_SECRET"])
    backup = {k: os.environ.get(k) for k in keys}
    os.environ.update(values)
    return backup


def _restore_env(backup: dict[str, str | None]) -> None:
    """Restore environment from backup."""
    for k, v in backup.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def copy_subset(target, *, background=False):
    corpus = pathlib.Path(__file__).resolve().parents[2] / "corpus"
    files = ["regulatory_seed/md/en/wikipedia_frtb.md"]
    if background:
        files.append("Background.md")
    for name in files:
        if (corpus / name).exists():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(corpus / name, target / name)
