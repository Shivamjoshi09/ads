import redis
from typing import Optional
from app.core.config import get_settings

class RedisSecretStore:
    """
    Stores the Google Ads refresh token in Redis (single-tenant).
    Extend to per-user keys if you support multi-account.
    """
    def __init__(self):
        s = get_settings()
        self.r = redis.from_url(s.REDIS_URL, decode_responses=True)
        self.key = "google_ads_refresh_token"

    def write_refresh_token(self, token: str) -> None:
        self.r.set(self.key, token)

    def read_refresh_token(self) -> Optional[str]:
        return self.r.get(self.key)

def get_secret_store():
    return RedisSecretStore()
