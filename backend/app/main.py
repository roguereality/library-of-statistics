import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.storage import StorageError
from app.daily_questions.routes import router as daily_questions_router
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

log = logging.getLogger("app")


@app.exception_handler(StorageError)
def storage_error_handler(request: Request, exc: StorageError):
    log.error("Storage failure on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=502, content={"detail": "File storage is temporarily unavailable"})


app.include_router(datasets_router)
app.include_router(statistics_router)
app.include_router(daily_questions_router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "version": settings.app_version}
