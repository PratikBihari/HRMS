from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "YDM HRMS"
    ENVIRONMENT: str = "development"
    TIMEZONE: str = "Asia/Kolkata"
    CURRENCY: str = "INR"

    DATABASE_URL: str = "sqlite:///./ydm_hrms.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET_KEY: str = "ydm-hrms-dev-jwt-secret-key-change-in-production-64chars-0001"
    JWT_REFRESH_SECRET_KEY: str = "ydm-hrms-dev-refresh-secret-key-change-in-production-0002"
    ENCRYPTION_KEY: str = "ydm-hrms-dev-encryption-passphrase-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 14
    COOKIE_SECURE: bool = False
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    STORAGE_DRIVER: str = "local"
    STORAGE_LOCAL_DIR: str = "./storage_data"
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_BUCKET: str = "ydm-hrms-files"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_REGION: str = "ap-south-1"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@ydmhrms.in"
    GOOGLE_CLIENT_ID: str = ""

    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_MINUTES: int = 15
    RATE_LIMIT_REQUESTS: int = 240
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
