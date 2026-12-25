from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import engine


def test_models_match_migrations(alembic_config: Config) -> None:
    # Fails if someone edits models.py and forgets the migration.
    command.check(alembic_config)


def test_migrations_can_be_undone_and_redone(alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


def test_search_indexes_have_the_right_type() -> None:
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'chunks'")
        )
        indexes = {row.indexname: row.indexdef for row in rows}
    assert "USING hnsw (embedding vector_cosine_ops)" in indexes["ix_chunks_embedding"]
    assert "USING gin (tsv)" in indexes["ix_chunks_tsv"]
