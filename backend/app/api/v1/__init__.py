from fastapi import APIRouter

from app.api.v1 import (
    admin,
    analytics,
    auth,
    inference,
    maintenance,
    map,
    media,
    ml_models,
    notifications,
    reports,
    users,
)

api_router = APIRouter()
for module in (auth, users, reports, media, inference, map, analytics, maintenance, notifications, ml_models,
               admin):
    api_router.include_router(module.router)
