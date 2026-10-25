from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.connectors import router as connectors_router
from app.api.files import router as files_router
from app.api.tasks import router as tasks_router
from app.api.conversations import router as conversations_router
from app.api.tickets import router as tickets_router
from app.api.integrations import router as integrations_router

router = APIRouter()

router.include_router(auth_router)
router.include_router(connectors_router)
router.include_router(files_router)
router.include_router(tasks_router)
router.include_router(conversations_router)
router.include_router(tickets_router)
router.include_router(integrations_router)

@router.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
