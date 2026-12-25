from alembic import command
from alembic.config import Config


def test_models_match_migrations(alembic_config: Config) -> None:
    # Fails if someone edits models.py and forgets the migration.
    command.check(alembic_config)


def test_migrations_can_be_undone_and_redone(alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
