from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.connectors import router as connectors_router
from app.api.files import router as files_router
from app.api.tickets import router as tickets_router
from app.api.integrations import router as integrations_router
from app.api.pending_actions import router as pending_actions_router
from app.api.automations import router as automations_router
from app.api.insights import router as insights_router
from app.api.dashboard import router as dashboard_router
from app.api.security_admin import router as security_admin_router
from app.api.onboarding import router as onboarding_router
from app.api.public_forms import router as public_forms_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(onboarding_router)
router.include_router(connectors_router)
router.include_router(files_router)
router.include_router(tickets_router)
router.include_router(integrations_router)
router.include_router(pending_actions_router)
router.include_router(automations_router)
router.include_router(insights_router)
router.include_router(dashboard_router)
router.include_router(security_admin_router)
router.include_router(public_forms_router)

@router.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
