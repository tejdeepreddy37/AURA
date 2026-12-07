from fastapi import APIRouter
from app.api.v1 import auth, governance, sessions, agents, integrations, analytics, investigations, relational, continuous_intelligence

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(governance.router, prefix="/governance", tags=["governance"])
api_router.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
api_router.include_router(agents.router, prefix="/agents", tags=["agents"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(integrations.router, prefix="/integrations", tags=["integrations"])
api_router.include_router(investigations.router, prefix="/investigations", tags=["investigations"])
api_router.include_router(relational.router, prefix="/relational", tags=["relational"])
api_router.include_router(continuous_intelligence.router, prefix="/continuous-intelligence", tags=["continuous-intelligence"])
