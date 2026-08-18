"""SQLite engine and session-factory helpers."""

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def database_url_for(data_root: Path) -> str:
    data_root.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(data_root / 'character_studio.db').as_posix()}"


def create_session_factory(database_url: str) -> sessionmaker[Session]:
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
        future=True,
    )
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

