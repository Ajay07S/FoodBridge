from fastapi import APIRouter

from app.routes import admin, assignments, auth, donations, health, organizations, requests

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(donations.router)
api_router.include_router(requests.router)
api_router.include_router(assignments.router)
api_router.include_router(admin.router)
