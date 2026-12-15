import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


class Base(DeclarativeBase):
    pass


def get_database_url(direct=False):
    key = "DIRECT_DATABASE_URL" if direct else "DATABASE_URL"

    url = os.getenv(key)

    if not url:
        raise RuntimeError(f"{key} is not configured")

    if url.startswith("postgresql://"):
        url = url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1
        )

    return url


@lru_cache
def get_engine():
    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=30,
        connect_args={"prepare_threshold": None}
    )


def get_db():
    with Session(get_engine()) as db:
        yield db