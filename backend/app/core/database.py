import logging
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.core.config import get_settings

logger = logging.getLogger(__name__)

Base = declarative_base()

_engine = None
_SessionLocal = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        connect_args = {}
        if settings.database_url.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
        elif settings.DATABASE_SSL:
            ca_path = settings.ssl_ca_path
            if ca_path is not None:
                connect_args = {"ssl": {"ca": str(ca_path)}}
            else:
                if settings.DATABASE_SSL_CA:
                    logger.warning("DATABASE_SSL_CA '%s' not found; falling back to ssl_mode=REQUIRED.", settings.DATABASE_SSL_CA)
                connect_args = {"ssl": {"ssl_mode": "REQUIRED"}}
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            pool_recycle=3600 if not settings.database_url.startswith("sqlite") else -1,
            connect_args=connect_args,
            future=True,
        )
    return _engine


def get_session_local():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
        )
    return _SessionLocal


def reset_db_engine() -> None:
    """Reset cached engine/sessionmaker (useful in tests or config reloads)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session."""
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> tuple[bool, str]:
    """Verify live database connectivity."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "connected"
    except Exception as exc:
        logger.error("Database connection check failed: %s", exc)
        return False, str(exc)


def init_db() -> None:
    """Create all tables if they do not exist."""
    from app.models import db_models  # noqa: F401
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
