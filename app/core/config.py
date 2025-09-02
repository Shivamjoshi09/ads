from functools import lru_cache
from pydantic import BaseSettings, Field, AnyHttpUrl
from typing import Optional

class Settings(BaseSettings):
    APP_NAME: str = "Google Ads Audit API"
    ENV: str = Field("development", regex="^(development|staging|production)$")
    API_PREFIX: str = "/api/v1"
    HOST: str = "0.0.0.0"
    PORT: int = 7000

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Google OAuth (Web Client)
    GA_CLIENT_ID: str
    GA_CLIENT_SECRET: str
    GA_REDIRECT_URI: AnyHttpUrl
    GA_SCOPES: str = "https://www.googleapis.com/auth/adwords"

    # Google Ads
    GA_DEVELOPER_TOKEN: str
    GA_LOGIN_CUSTOMER_ID: Optional[str] = None
    GOOGLE_ADS_API_VERSION: str = "v20"

    # Redis (state + token store)
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    OAUTH_STATE_TTL_SEC: int = 600

    # Only Redis backend (kept regex to avoid old env errors)
    SECRET_BACKEND: str = Field("redis", regex="^(aws|file|redis)$")

    # (compat placeholders, unused in redis mode)
    SECRETS_FILE_PATH: str = "/run/secrets/google-ads-refresh.json"
    AWS_REGION: Optional[str] = None
    AWS_SECRET_NAME: str = "google-ads/refresh-token"

    LOG_LEVEL: str = Field("DEBUG", regex="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")

    class Config:
        env_file = ".env"
        case_sensitive = True

@lru_cache()
def get_settings() -> Settings:
    return Settings()
