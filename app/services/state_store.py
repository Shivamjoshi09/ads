import time, secrets
import redis
from app.core.config import get_settings

class RedisStateStore:
    def __init__(self):
        s = get_settings()
        self.ttl = s.OAUTH_STATE_TTL_SEC
        try:
            self.r = redis.from_url(s.REDIS_URL, decode_responses=True)
            self.r.ping()
            self.disabled = False
        except Exception:
            self.disabled = True
            self._mem = {}

    def new_state(self) -> str:
        state = secrets.token_urlsafe(24)
        if self.disabled:
            self._mem[state] = int(time.time())
        else:
            self.r.setex(f"oauth_state:{state}", self.ttl, str(int(time.time())))
        return state

    def consume(self, state: str) -> None:
        if self.disabled:
            if state not in self._mem:
                raise ValueError("Invalid or expired state")
            del self._mem[state]
        else:
            key = f"oauth_state:{state}"
            v = self.r.get(key)
            if not v:
                raise ValueError("Invalid or expired state")
            self.r.delete(key)
