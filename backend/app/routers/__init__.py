from app.routers.auth import router as auth_router
from app.routers.subjects import router as subjects_router
from app.routers.questions import router as questions_router
from app.routers.practice import router as practice_router
from app.routers.stats import router as stats_router

__all__ = [
    "auth_router",
    "subjects_router",
    "questions_router",
    "practice_router",
    "stats_router"
]
