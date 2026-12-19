from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.datasets.routes import router as datasets_router
from app.statistics.routes import router as statistics_router

settings = get_settings()

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(datasets_router)
app.include_router(statistics_router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "version": settings.app_version}
