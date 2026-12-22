"""Explainable match-evaluation detail endpoints.

Access control mirrors the patient endpoints: a patient-data API key
(``X-Patient-API-Key``) is required, enforced by :func:`require_patient_access`.
An evaluation belongs to a patient profile, so it is protected by the same
patient-data scope (least privilege).

The response is a transparent, criterion-by-criterion explanation of an
informational comparison. It is never a diagnosis, a treatment recommendation,
or a declaration of clinical eligibility.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_eligibility_matching_service
from app.core.security import require_patient_access
from app.schemas.eligibility import MatchEvaluationDetailResponse

router = APIRouter(
    prefix="/matches",
    tags=["patients"],
    dependencies=[Depends(require_patient_access)],
)


@router.get(
    "/{evaluation_id}",
    response_model=MatchEvaluationDetailResponse,
    summary="Get the full detail of a stored match evaluation",
)
def get_match_evaluation(
    evaluation_id: str,
    matching=Depends(get_eligibility_matching_service),
) -> MatchEvaluationDetailResponse:
    """Return the full criterion-by-criterion explanation of one stored evaluation."""
    detail = matching.evaluation_detail(evaluation_id)
    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation not found."
        )
    return detail
