"""Aggregated API v1 router."""

from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.admin_hybrid import router as admin_hybrid_router
from app.api.v1.admin_operations import router as admin_operations_router
from app.api.v1.admin_semantic import router as admin_semantic_router
from app.api.v1.auth import router as auth_router
from app.api.v1.consent import router as consent_router
from app.api.v1.evaluation import router as evaluation_router
from app.api.v1.institutions import router as institutions_router
from app.api.v1.matches import router as matches_router
from app.api.v1.patients import router as patients_router
from app.api.v1.pilot_feedback import router as pilot_feedback_router
from app.api.v1.registries import router as registries_router
from app.api.v1.search import router as search_router
from app.api.v1.sites import router as sites_router
from app.api.v1.trials import router as trials_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(consent_router)
api_v1_router.include_router(evaluation_router)
api_v1_router.include_router(trials_router)
api_v1_router.include_router(registries_router)
api_v1_router.include_router(search_router)
api_v1_router.include_router(sites_router)
api_v1_router.include_router(patients_router)
api_v1_router.include_router(matches_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(admin_operations_router)
api_v1_router.include_router(admin_semantic_router)
api_v1_router.include_router(admin_hybrid_router)
api_v1_router.include_router(institutions_router)
api_v1_router.include_router(pilot_feedback_router)
