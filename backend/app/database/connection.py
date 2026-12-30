import logging
from urllib.parse import unquote, urlsplit

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL

from app.config import settings

logger = logging.getLogger(__name__)

_engine: Engine | None = None


def build_sqlalchemy_url(raw_url: str) -> str | URL:
    """Convert a PostgreSQL connection string into a SQLAlchemy psycopg3 URL.

    Safely handles special characters (such as unencoded '@' or '#' in passwords)
    and ensures SQLAlchemy uses the `postgresql+psycopg` driver.
    """
    cleaned = raw_url.strip()
    if not cleaned:
        raise ValueError("DATABASE_URL is not configured.")

    # Non-Postgres URLs (e.g., SQLite in isolated unit tests) pass straight through.
    if not cleaned.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        return cleaned

    scheme_split = cleaned.split("://", 1)
    if len(scheme_split) != 2:
        raise ValueError("Invalid DATABASE_URL format.")
    _, remainder = scheme_split

    # Split credentials from host using the *last* '@' so unencoded '@' inside
    # passwords does not break URI parsing.
    if "@" in remainder:
        userinfo, host_and_path = remainder.rsplit("@", 1)
        if ":" in userinfo:
            username, password = userinfo.split(":", 1)
            username = unquote(username)
            password = unquote(password)
        else:
            username = unquote(userinfo)
            password = None
    else:
        username = None
        password = None
        host_and_path = remainder

    parsed = urlsplit(f"postgresql://{host_and_path}")
    database = unquote(parsed.path.lstrip("/")) if parsed.path else None

    query_dict: dict[str, str] = {}
    if parsed.query:
        for pair in parsed.query.split("&"):
            if "=" in pair:
                k, v = pair.split("=", 1)
                query_dict[unquote(k)] = unquote(v)

    return URL.create(
        drivername="postgresql+psycopg",
        username=username,
        password=password,
        host=parsed.hostname,
        port=parsed.port,
        database=database,
        query=query_dict,
    )


def get_engine() -> Engine:
    """Return a lazily initialized singleton SQLAlchemy engine."""
    global _engine
    if _engine is not None:
        return _engine

    raw_url = settings.database_url
    if not raw_url:
        raise RuntimeError("DATABASE_URL environment variable is not configured.")

    sa_url = build_sqlalchemy_url(raw_url)
    is_postgres = (
        isinstance(sa_url, URL)
        and sa_url.drivername.startswith("postgresql")
    )

    connect_args: dict[str, object] = {}
    engine_kwargs: dict[str, object] = {
        "pool_pre_ping": True,
        "future": True,
    }

    if is_postgres:
        connect_args["connect_timeout"] = settings.db_connect_timeout_seconds
        host = (sa_url.host or "").lower()
        if "supabase." in host and "sslmode" not in (sa_url.query or {}):
            connect_args["sslmode"] = "require"
        # Safe defaults for Supabase Session/Transaction poolers.
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    _engine = create_engine(sa_url, connect_args=connect_args, **engine_kwargs)
    return _engine


def check_database_connection() -> bool:
    """Execute SELECT 1 against the configured database without leaking details."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar_one()
            return result == 1
    except Exception as exc:
        logger.warning("Database health check failed (%s).", type(exc).__name__)
        return False
