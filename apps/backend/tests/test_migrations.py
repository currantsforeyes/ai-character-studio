from pathlib import Path

from sqlalchemy import create_engine, inspect

from migration_helpers import migrate_database
from character_studio_backend.db.database import database_url_for


def test_clean_database_migration_creates_expected_tables(tmp_path: Path) -> None:
    database_url = database_url_for(tmp_path / "character-studio-data")

    migrate_database(database_url)

    engine = create_engine(database_url)
    tables = set(inspect(engine).get_table_names())

    assert {
        "alembic_version",
        "characters",
        "character_references",
        "generation_jobs",
        "generated_assets",
    }.issubset(tables)
