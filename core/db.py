"""Conexiune SQLAlchemy / PostGIS și utilitare GeoPandas comune tuturor modulelor."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import geopandas as gpd
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from core.config import DATABASE_URL

_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_engine(database_url: str | None = None) -> Engine:
    """Returnează instanța SQLAlchemy Engine conectată la PostGIS (Docker)."""
    global _ENGINE
    if database_url is not None:
        return create_engine(database_url, pool_pre_ping=True, future=True)
    if _ENGINE is None:
        _ENGINE = create_engine(DATABASE_URL, pool_pre_ping=True, future=True)
    return _ENGINE


@contextmanager
def get_session(engine: Engine | None = None) -> Iterator[Session]:
    """Context manager tranzacțional pentru sesiuni SQLAlchemy."""
    global _SESSION_FACTORY
    target_engine = engine or get_engine()
    if engine is not None:
        factory = sessionmaker(bind=target_engine, expire_on_commit=False)
    else:
        if _SESSION_FACTORY is None:
            _SESSION_FACTORY = sessionmaker(bind=target_engine, expire_on_commit=False)
        factory = _SESSION_FACTORY

    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_postgis(engine: Engine | None = None) -> dict[str, str]:
    """Verifică dacă baza PostgreSQL și extensia PostGIS sunt active."""
    target_engine = engine or get_engine()
    with target_engine.connect() as conn:
        pg_version = conn.execute(text("SELECT version();")).scalar_one()
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis;"))
        conn.commit()
        postgis_version = conn.execute(
            text("SELECT PostGIS_Full_Version();")
        ).scalar_one()
    return {
        "postgres_version": str(pg_version),
        "postgis_version": str(postgis_version),
    }


def execute_sql_file(sql_path: Path, engine: Engine | None = None) -> None:
    """Execută un fișier DDL/SQL (ex. schema.sql) într-o tranzacție."""
    sql_content = sql_path.read_text(encoding="utf-8")
    target_engine = engine or get_engine()
    with target_engine.begin() as conn:
        conn.exec_driver_sql(sql_content)


def read_postgis_gdf(
    sql: str,
    params: dict[str, Any] | None = None,
    geom_col: str = "geom",
    engine: Engine | None = None,
) -> gpd.GeoDataFrame:
    """Execută un query spațial PostGIS și întoarce direct un GeoDataFrame."""
    target_engine = engine or get_engine()
    with target_engine.connect() as conn:
        return gpd.read_postgis(
            sql=text(sql),
            con=conn,
            geom_col=geom_col,
            params=params or {},
        )
