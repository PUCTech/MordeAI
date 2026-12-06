import logging
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.core.config import settings

logger = logging.getLogger(__name__)
Base = declarative_base()

_engine = None
_SessionLocal = None


def ensure_schema_updates(target_engine=None) -> None:
    """Aplica ajustes idempotentes de schema em bancos PostgreSQL ja provisionados."""
    engine = target_engine or get_engine()
    if engine.dialect.name != "postgresql":
        return

    statements = [
        'ALTER TABLE IF EXISTS public."Visita" ADD COLUMN IF NOT EXISTS "ValorGasto" numeric(10, 2);',
        'ALTER TABLE IF EXISTS public."Usuario" ADD COLUMN IF NOT EXISTS "IsAdmin" boolean NOT NULL DEFAULT false;',
        'ALTER TABLE IF EXISTS public."Usuario" DROP CONSTRAINT IF EXISTS "Usuario_Nome_key";',
        """
        DO $$
        DECLARE
          c_name text;
        BEGIN
          FOR c_name IN
            SELECT con.conname
            FROM pg_constraint con
            JOIN pg_class rel ON rel.oid = con.conrelid
            JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
            JOIN pg_attribute att ON att.attrelid = rel.oid AND att.attnum = ANY(con.conkey)
            WHERE nsp.nspname = 'public'
              AND rel.relname = 'Usuario'
              AND con.contype = 'u'
              AND array_length(con.conkey, 1) = 1
              AND att.attname = 'Nome'
          LOOP
            EXECUTE format('ALTER TABLE public."Usuario" DROP CONSTRAINT IF EXISTS %I', c_name);
          END LOOP;
        END $$;
        """,
    ]

    for stmt in statements:
        try:
            with engine.begin() as conn:
                conn.execute(text(stmt))
        except SQLAlchemyError as exc:
            logger.warning("Nao foi possivel aplicar ajuste automatico de schema: %s", exc)


def get_engine():
    global _engine
    if _engine is None:
        db_url = settings.sqlalchemy_database_url
        if not db_url:
            raise ValueError(
                "DATABASE_URL nao configurada no arquivo .env. "
                "Exemplo: postgresql://usuario:senha@host:5432/postgres"
            )
        _engine = create_engine(
            db_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
        )
    return _engine


def get_sessionmaker():
    global _SessionLocal
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Dependency do FastAPI para injetar sessao de banco de dados por requisicao."""
    SessionLocal = get_sessionmaker()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
