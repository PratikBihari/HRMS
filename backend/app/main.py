import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.cache import cache_manager
from app.core.config import get_settings
from app.core.database import SessionLocal

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging.getLogger("ydm.app").info("YDM HRMS API started in %s mode (%s)", settings.ENVIRONMENT, settings.TIMEZONE)
    yield


app = FastAPI(
    title="YDM HRMS Enterprise API",
    version="1.0.0",
    description="Multi-Tenant Enterprise Human Resource Management System for India (INR, Asia/Kolkata, DPDP Act 2023)",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    allowed, remaining = cache_manager.check_rate_limit(
        f"{client_ip}:{request.url.path}",
        settings.RATE_LIMIT_REQUESTS,
        settings.RATE_LIMIT_WINDOW_SECONDS,
    )
    if not allowed:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Please retry shortly."},
        )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), camera=()"
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    return response


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "ydm-hrms-api", "timezone": settings.TIMEZONE, "currency": settings.CURRENCY}


@app.get("/ready", tags=["Health"])
def readiness_check():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    finally:
        db.close()


app.include_router(api_router, prefix="/api/v1")
