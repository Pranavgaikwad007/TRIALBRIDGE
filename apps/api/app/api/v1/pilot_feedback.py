"""Phase 20: Privacy-safe pilot stakeholder feedback endpoints.

Does not collect medical records or patient-identifying prose. Feedback is
subjective usability/reliability input and is NEVER treated as clinical validation.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.auth_deps import AuthenticatedUser, get_current_user, require_roles
from app.models.enums import UserRole

FeedbackCategory = Literal[
    "search_relevance",
    "trial_accuracy",
    "matching_clarity",
    "onboarding_usability",
    "centre_workflow",
    "enquiry_experience",
    "accessibility",
    "performance",
    "reliability",
    "privacy_concern",
]
FeedbackStatus = Literal["NEW", "REVIEWING", "RESOLVED", "DISMISSED"]
FeedbackSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


@dataclass
class FeedbackItem:
    id: str
    category: FeedbackCategory
    summary: str
    severity: FeedbackSeverity
    status: FeedbackStatus = "NEW"
    resolution_notes: str | None = None
    submitted_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class FeedbackStore:
    """Bounded in-memory store for pilot feedback (no medical data)."""

    def __init__(self, *, max_items: int = 500) -> None:
        self._lock = threading.Lock()
        self._max_items = max(1, max_items)
        self._items: OrderedDict[str, FeedbackItem] = OrderedDict()

    def submit(
        self, *, category: FeedbackCategory, summary: str, severity: FeedbackSeverity
    ) -> dict:
        item = FeedbackItem(
            id=f"FB-{uuid4().hex[:8].upper()}",
            category=category,
            summary=summary.strip()[:1000],
            severity=severity,
        )
        with self._lock:
            self._items[item.id] = item
            while len(self._items) > self._max_items:
                self._items.popitem(last=False)
        return asdict(item)

    def list_all(self) -> list[dict]:
        with self._lock:
            return [asdict(i) for i in reversed(list(self._items.values()))]

    def update(
        self,
        feedback_id: str,
        *,
        status: FeedbackStatus | None = None,
        resolution_notes: str | None = None,
    ) -> dict | None:
        with self._lock:
            item = self._items.get(feedback_id)
            if item is None:
                return None
            if status is not None:
                item.status = status
            if resolution_notes is not None:
                item.resolution_notes = resolution_notes[:1000]
            return asdict(item)

    def reset(self) -> None:
        with self._lock:
            self._items.clear()


feedback_store = FeedbackStore()

router = APIRouter(tags=["pilot-feedback"])


class FeedbackCreateRequest(BaseModel):
    category: FeedbackCategory
    summary: str = Field(..., min_length=5, max_length=1000)
    severity: FeedbackSeverity = "MEDIUM"


class FeedbackUpdateRequest(BaseModel):
    status: FeedbackStatus | None = None
    resolution_notes: str | None = Field(default=None, max_length=1000)


@router.post(
    "/pilot/feedback",
    status_code=status.HTTP_201_CREATED,
    summary="Submit pilot feedback (no medical details)",
)
def submit_feedback(
    payload: FeedbackCreateRequest,
    _current: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return feedback_store.submit(
        category=payload.category,
        summary=payload.summary,
        severity=payload.severity,
    )


@router.get(
    "/admin/operations/feedback",
    summary="List pilot feedback (admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
def list_feedback() -> list[dict]:
    return feedback_store.list_all()


@router.patch(
    "/admin/operations/feedback/{feedback_id}",
    summary="Update pilot feedback status (admin only)",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
def update_feedback(
    feedback_id: str,
    payload: FeedbackUpdateRequest,
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    updated = feedback_store.update(
        feedback_id,
        status=payload.status,
        resolution_notes=payload.resolution_notes,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Feedback item not found.")
    return updated
