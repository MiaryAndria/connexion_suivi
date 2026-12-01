from fastapi import APIRouter

from app.api.v1.endpoints import auth, settings, top, traffic, users

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(traffic.router)
api_router.include_router(top.router)
api_router.include_router(settings.router)
