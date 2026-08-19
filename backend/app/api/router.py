from fastapi import APIRouter

from app.api.routes import admin, admin_ai, auth, health, knowledge, tickets

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, tags=["authentication"])
api_router.include_router(tickets.router, tags=["tickets"])
api_router.include_router(admin.router, tags=["administrator tickets"])
api_router.include_router(admin_ai.router, tags=["administrator AI"])
api_router.include_router(knowledge.public_router, tags=["knowledge base"])
api_router.include_router(knowledge.admin_router, tags=["administrator knowledge base"])
