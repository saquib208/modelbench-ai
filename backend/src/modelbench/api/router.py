"""Top-level API router."""

from fastapi import APIRouter, Depends

from modelbench.api.v1.access_requests import router as access_requests_router
from modelbench.api.v1.analytics import router as analytics_router
from modelbench.api.v1.applications import router as applications_router
from modelbench.api.v1.applications import traces_router
from modelbench.api.v1.auth import auth_router, users_router
from modelbench.api.v1.datasets import router as datasets_router
from modelbench.api.v1.evaluators import router as evaluators_router
from modelbench.api.v1.experiments import (
    comparisons_router,
    evaluations_router,
    executions_router,
    human_reviews_router,
    reports_router,
)
from modelbench.api.v1.experiments import router as experiments_router
from modelbench.api.v1.health import router as health_router
from modelbench.api.v1.models import providers_router
from modelbench.api.v1.models import router as models_router
from modelbench.api.v1.red_team import router as red_team_router
from modelbench.api.v1.regression import router as regression_router
from modelbench.api.v1.security import router as security_router
from modelbench.api.v1.test_suites import router as test_suites_router
from modelbench.api.v1.workspace import (
    api_keys_router,
    audit_logs_router,
    settings_router,
    summary_router,
)
from modelbench.core.auth import require_api_auth

api_router = APIRouter(dependencies=[Depends(require_api_auth)])
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(access_requests_router)
api_router.include_router(models_router)
api_router.include_router(providers_router)
api_router.include_router(applications_router)
api_router.include_router(traces_router)
api_router.include_router(datasets_router)
api_router.include_router(evaluators_router)
api_router.include_router(test_suites_router)
api_router.include_router(experiments_router)
api_router.include_router(executions_router)
api_router.include_router(evaluations_router)
api_router.include_router(comparisons_router)
api_router.include_router(human_reviews_router)
api_router.include_router(reports_router)
api_router.include_router(regression_router)
api_router.include_router(red_team_router)
api_router.include_router(security_router)
api_router.include_router(summary_router)
api_router.include_router(settings_router)
api_router.include_router(api_keys_router)
api_router.include_router(audit_logs_router)
api_router.include_router(analytics_router)
