import json
import logging
import time
from collections import defaultdict
from typing import Any, Optional

from app.core.config import get_settings

logger = logging.getLogger("ydm.cache")
settings = get_settings()


class CacheManager:
    """Redis-backed cache & rate limiter with automatic in-memory fallback for standalone dev/testing."""

    def __init__(self) -> None:
        self._redis = None
        self._redis_checked = False
        self._mem_store: dict[str, tuple[float | None, str]] = {}
        self._rate_buckets: dict[str, list[float]] = defaultdict(list)

    def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        if not settings.REDIS_URL or settings.REDIS_URL.startswith("memory://"):
            return None
        try:
            import redis

            client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.5)
            client.ping()
            self._redis = client
            logger.info("Connected to Redis cache")
        except Exception as exc:
            logger.warning("Redis unavailable (%s); using in-memory fallback cache", exc)
            self._redis = None
        return self._redis

    def get(self, key: str) -> Optional[Any]:
        client = self._get_redis()
        if client is not None:
            raw = client.get(key)
            return json.loads(raw) if raw else None
        entry = self._mem_store.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if expires_at is not None and time.time() > expires_at:
            self._mem_store.pop(key, None)
            return None
        return json.loads(raw)

    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        raw = json.dumps(value, default=str)
        client = self._get_redis()
        if client is not None:
            client.setex(key, ttl_seconds, raw)
            return
        expires_at = time.time() + ttl_seconds if ttl_seconds > 0 else None
        self._mem_store[key] = (expires_at, raw)

    def delete(self, key: str) -> None:
        client = self._get_redis()
        if client is not None:
            client.delete(key)
            return
        self._mem_store.pop(key, None)

    def check_rate_limit(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        """Returns (allowed, remaining)."""
        now = time.time()
        client = self._get_redis()
        if client is not None:
            pipe = client.pipeline()
            bucket_key = f"rl:{key}"
            pipe.zremrangebyscore(bucket_key, 0, now - window_seconds)
            pipe.zcard(bucket_key)
            pipe.zadd(bucket_key, {f"{now}": now})
            pipe.expire(bucket_key, window_seconds)
            _, count, _, _ = pipe.execute()
            remaining = max(0, max_requests - int(count) - 1)
            return int(count) < max_requests, remaining

        bucket = [ts for ts in self._rate_buckets[key] if ts > now - window_seconds]
        if len(bucket) >= max_requests:
            self._rate_buckets[key] = bucket
            return False, 0
        bucket.append(now)
        self._rate_buckets[key] = bucket
        return True, max(0, max_requests - len(bucket))


cache_manager = CacheManager()
