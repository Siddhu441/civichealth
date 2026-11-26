from fastapi import APIRouter

from app.api.v1.routers import admin, alerts, auth, dashboard, datasets, facilities, funds, health_impact, meta, reports

api_router = APIRouter()
for r in (meta, auth, dashboard, datasets, funds, facilities, health_impact, alerts, reports, admin):
    api_router.include_router(r.router)
