import psycopg
from psycopg.rows import dict_row

from .config import require_env


def connect():
    return psycopg.connect(
        require_env("DATABASE_URL"),
        sslmode="verify-full",
        sslrootcert=require_env("DB_SSL_ROOT_CERT"),
        connect_timeout=10,
        row_factory=dict_row,
    )


def get_db():
    # A fresh connection per request; rollback on failure and always close.
    with connect() as conn:
        yield conn
