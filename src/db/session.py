from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config import settings


def build_engine_args(raw_url: str):
    url = make_url(raw_url.strip())
    query = dict(url.query)
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    url = url.set(drivername="postgresql+asyncpg", query=query)
    connect_args = {"ssl": True} if sslmode in {"require", "verify-ca", "verify-full"} else {}
    return url, connect_args


_url, _connect_args = build_engine_args(settings.database_url)

engine = create_async_engine(_url, pool_pre_ping=True, connect_args=_connect_args)
session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
