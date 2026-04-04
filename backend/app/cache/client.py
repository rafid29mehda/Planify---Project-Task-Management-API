import json
import logging
from typing import Any
import redis.asyncio as aioredis
from app.config import settings

logger = logging.getLogger("taskflow.cache")

_pool: aioredis.Redis | None = None


def get_redis_pool() -> aioredis.Redis:
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
        )
    return _pool


async def close_redis_pool() -> None:
    global _pool
    if _pool:
        await _pool.aclose()
        _pool = None


class CacheClient:
    def __init__(self, redis: aioredis.Redis):
        self._redis = redis

    async def get(self, key: str) -> Any | None:
        try:
            value = await self._redis.get(key)
            if value is None:
                return None
            return json.loads(value)
        except Exception as exc:
            logger.warning(f"Cache GET error for key={key}: {exc}")
            return None

    async def set(self, key: str, value: Any, ttl: int) -> None:
        try:
            await self._redis.set(key, json.dumps(value, default=str), ex=ttl)
        except Exception as exc:
            logger.warning(f"Cache SET error for key={key}: {exc}")

    async def delete(self, *keys: str) -> None:
        try:
            if keys:
                await self._redis.delete(*keys)
        except Exception as exc:
            logger.warning(f"Cache DELETE error for keys={keys}: {exc}")

    async def exists(self, key: str) -> bool:
        try:
            return bool(await self._redis.exists(key))
        except Exception as exc:
            logger.warning(f"Cache EXISTS error for key={key}: {exc}")
            return False

    async def setex(self, key: str, value: str, ttl: int) -> None:
        """Store a plain string with TTL (used for token blacklist)."""
        try:
            await self._redis.set(key, value, ex=ttl)
        except Exception as exc:
            logger.warning(f"Cache SETEX error for key={key}: {exc}")
