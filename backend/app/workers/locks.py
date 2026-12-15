from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.database import get_database_url


LOCK_NAMESPACE = 74201


@lru_cache
def get_lock_engine():

    return create_engine(
        get_database_url(direct=True),
        poolclass=NullPool,
        isolation_level="AUTOCOMMIT"
    )


@contextmanager
def integration_lock(integration_id):

    params = {
        "namespace": LOCK_NAMESPACE,
        "integration_id": integration_id
    }

    with get_lock_engine().connect() as connection:

        acquired = connection.execute(
            text(
                "SELECT pg_try_advisory_lock("
                ":namespace, :integration_id)"
            ),
            params
        ).scalar_one()

        try:
            yield acquired

        finally:
            if acquired:

                connection.execute(
                    text(
                        "SELECT pg_advisory_unlock("
                        ":namespace, :integration_id)"
                    ),
                    params
                )