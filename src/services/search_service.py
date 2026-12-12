import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from loguru import logger
from redis.asyncio import Redis
from telethon import TelegramClient
from telethon.errors import FloodWaitError

from src.config import settings

CACHE_TTL = 300  # канал перечитуємо не частіше ніж раз на 5 хвилин
FETCH_LIMIT = 500


@dataclass
class Post:
    id: int
    chat_id: int
    text: str
    date: datetime
    url: str


_cache: dict = {"time": float("-inf"), "posts": []}
_lock = asyncio.Lock()


async def get_recent_posts(client: TelegramClient) -> list[Post]:
    async with _lock:
        if time.monotonic() - _cache["time"] < CACHE_TTL:
            return _cache["posts"]

        cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.max_order_age_hours)
        posts: list[Post] = []
        try:
            async for msg in client.iter_messages(settings.source_channel, limit=FETCH_LIMIT):
                if msg.date < cutoff:
                    break
                text = (msg.raw_text or "").strip()
                if text:
                    posts.append(
                        Post(
                            id=msg.id,
                            chat_id=msg.chat_id,
                            text=text,
                            date=msg.date,
                            url=f"https://t.me/{settings.source_channel}/{msg.id}",
                        )
                    )
        except FloodWaitError as e:
            logger.warning("FloodWait {}с, повертаю кеш", e.seconds)
            return _cache["posts"]

        _cache.update(time=time.monotonic(), posts=posts)
        return posts


async def check_limit(redis: Redis, user_id: int) -> int:
    """Повертає секунди очікування. 0 означає, що пошук дозволено."""
    block_key = f"block:{user_id}"
    ttl = await redis.ttl(block_key)
    if ttl > 0:
        return ttl

    cnt_key = f"cnt:{user_id}"
    cnt = await redis.incr(cnt_key)
    if cnt == 1:
        await redis.expire(cnt_key, settings.cooldown_minutes * 60)

    if cnt > settings.searches_before_cooldown:
        pause = settings.cooldown_minutes * 60
        await redis.set(block_key, 1, ex=pause)
        await redis.delete(cnt_key)
        return pause
    return 0


def _seen_key(user_id: int) -> str:
    return f"seen:{user_id}"


async def find_next_order(
    redis: Redis, client: TelegramClient, user_id: int, keywords: list[str]
) -> Post | None:
    words = [k.strip().lower() for k in keywords if k.strip()]
    key = _seen_key(user_id)

    for post in await get_recent_posts(client):
        text = post.text.lower()
        if words and not any(w in text for w in words):
            continue
        if await redis.sismember(key, post.id):
            continue
        await redis.sadd(key, post.id)
        await redis.expire(key, (settings.max_order_age_hours + 1) * 3600)
        return post
    return None


async def forget_post(redis: Redis, user_id: int, post_id: int) -> None:
    await redis.srem(_seen_key(user_id), post_id)