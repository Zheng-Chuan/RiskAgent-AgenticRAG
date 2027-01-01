"""Strict local fixtures for the retrieval integration tests."""
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


def prepare_retrieval(case: TestCase, *, cva: bool = True, wiki: bool = True) -> tuple[Path, Path]:
    """Keep per-test retrieval settings and temporary indices isolated, even on setup failure."""
    env = patch.dict(os.environ)
    env.start()
    case.addCleanup(env.stop)
    os.environ.setdefault("EMBEDDINGS_PROVIDER", "hf")
    if os.getenv("RISKAGENT_USE_DOCKER_MILVUS", "").lower().strip() not in ("true", "1", "yes"):
        for key in ("MILVUS_URI", "MILVUS_HOST", "MILVUS_PORT"):
            os.environ.pop(key, None)
        os.environ["MILVUS_WAIT_READY"] = "false"
    os.environ.setdefault("RISKAGENT_RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")

    temp = TemporaryDirectory()
    case.addCleanup(temp.cleanup)
    root = Path(temp.name)
    target = root / "corpus"
    project_root = Path(__file__).resolve().parents[1]
    files = ["Background.md", "acceptance/frtb_icma.md"]
    if cva:
        files.append("acceptance/cva_cfi.md")
    if wiki:
        files.append("regulatory_seed/md/en/wikipedia_frtb.md")
    for name in files:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(project_root / "corpus" / name, target / name)
    return target, root / "milvus"
