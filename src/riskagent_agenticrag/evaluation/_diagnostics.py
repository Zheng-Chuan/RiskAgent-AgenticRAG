"""Opt-in report diagnostics shared by the report and citation workers."""
import json
import os
import time
import urllib.request
from pathlib import Path
from typing import Any


def emit(location: str, hypothesis_id: str, msg: str, *, data: dict[str, Any] | None = None) -> None:
    env_path = Path(".dbg/report-hang.env")
    debug_url = "http://127.0.0.1:7777/event"
    session_id = "report-hang"
    try:
        content = env_path.read_text(encoding="utf-8")
        for line in content.splitlines():
            if line.startswith("DEBUG_SERVER_URL="):
                debug_url = line.split("=", 1)[1].strip() or debug_url
            elif line.startswith("DEBUG_SESSION_ID="):
                session_id = line.split("=", 1)[1].strip() or session_id
    except Exception:
        return
    payload = {
        "sessionId": session_id,
        "runId": str(os.getenv("RISKAGENT_DEBUG_RUN_ID", "pre-fix") or "pre-fix"),
        "hypothesisId": hypothesis_id,
        "location": location,
        "msg": f"[DEBUG] {msg}",
        "data": data or {},
        "ts": int(time.time() * 1000),
    }
    try:
        urllib.request.urlopen(
            urllib.request.Request(
                debug_url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            ),
            timeout=0.8,
        ).read()
    except Exception:
        pass
