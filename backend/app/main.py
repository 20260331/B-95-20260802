from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine, Base
from app.routers import auth_router, subjects_router, questions_router, practice_router, stats_router

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Quiz Master API",
    description="题库练习网站后端 API",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(subjects_router)
app.include_router(questions_router)
app.include_router(practice_router)
app.include_router(stats_router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "message": "Quiz Master API is running"}


@app.get("/")
def root():
    return {"message": "Welcome to Quiz Master API. Visit /docs for API documentation."}
