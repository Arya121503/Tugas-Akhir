from __future__ import annotations

import base64
import json
import urllib.request
from typing import Any


def trigger_dag_run(
    *,
    base_url: str,
    dag_id: str,
    username: str,
    password: str,
    conf: dict[str, Any] | None = None,
    timeout_seconds: int = 5,
) -> dict[str, Any]:
    """Trigger an Airflow DAG run via REST API.

    Airflow endpoint:
      POST {base_url}/api/v1/dags/{dag_id}/dagRuns

    Returns a dict with either `success: True` and `response`, or `success: False` and `error`.
    """

    base_url = (base_url or "").rstrip("/")
    if not base_url:
        return {"success": False, "error": "Missing base_url"}

    url = f"{base_url}/api/v1/dags/{dag_id}/dagRuns"

    payload: dict[str, Any] = {}
    if conf is not None:
        payload["conf"] = conf

    data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
    req = urllib.request.Request(url=url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")

    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    req.add_header("Authorization", f"Basic {token}")

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            try:
                body_json = json.loads(body)
            except Exception:
                body_json = body
            return {
                "success": True,
                "status": resp.status,
                "response": body_json,
            }
    except Exception as e:
        return {"success": False, "error": str(e), "url": url}
