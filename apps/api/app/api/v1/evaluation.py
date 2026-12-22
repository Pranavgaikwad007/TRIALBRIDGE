"""Read-only endpoint serving the latest measured AI evaluation report."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/evaluation", tags=["evaluation"])

_REPORT_PATH = Path(__file__).resolve().parents[4] / "eval" / "latest_report.json"


@router.get(
    "/latest",
    summary="Get the latest measured AI evaluation report",
)
def get_latest_evaluation_report() -> dict[str, Any]:
    """Return the actual JSON output written by ``scripts/run_evaluation.py``.

    Never fabricates metrics: returns HTTP 404 when no evaluation run has been
    executed yet.
    """
    if not _REPORT_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation report found. Run scripts/run_evaluation.py first.",
        )
    return json.loads(_REPORT_PATH.read_text(encoding="utf-8"))
