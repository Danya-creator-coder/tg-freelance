import hashlib
import ssl

from redis.asyncio import Redis

from src.config import settings

DEDUP_TTL_SECONDS = 604800
_redis: Redis | None = None


def normalize_text(text: str) -> str:
    return " ".join(text.casefold().split())


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def clean_redis_url(url: str) -> str:
    value = url.strip()
    if value.lower().startswith("redis_url="):
        value = value.split("=", 1)[1].strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
        value = value[1:-1]
    return value


def redis_client() -> Redis:
    global _redis
    if _redis is None:
        url = clean_redis_url(settings.redis_url)
        if not url.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL должен начинаться с redis:// или rediss://")
        params: dict[str, object] = {"decode_responses": True}
        if url.startswith("rediss://"):
            params["ssl_cert_reqs"] = ssl.CERT_REQUIRED
        _redis = Redis.from_url(url, **params)
    return _redis


def _dedup_key(text: str) -> str:
    return f"dedup:{content_hash(text)}"


async def is_duplicate(text: str) -> bool:
    """True, если такой текст уже встречался за последние 7 дней."""
    stored = await redis_client().set(_dedup_key(text), "1", nx=True, ex=DEDUP_TTL_SECONDS)
    return not stored


async def forget(text: str) -> None:
    """Снимает отметку, если разбор поста оборвался и его нужно увидеть снова."""
    await redis_client().delete(_dedup_key(text))


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.aclose()
        _redis = None
