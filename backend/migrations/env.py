
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import settings
from app.db.session import Base
import app.models

config = context.config

database_targets = {
    "dev": settings.DATABASE_URL,
    "test": settings.TEST_DATABASE_URL,
    "prod": settings.PROD_DATABASE_URL,
}

migration_target = settings.ALEMBIC_DB_TARGET.strip().lower()

if migration_target not in database_targets:
    raise RuntimeError(
        "ALEMBIC_DB_TARGET must be explicitly set to "
        "'dev', 'test', or 'prod'."
    )

migration_database_url = database_targets[migration_target]

if not migration_database_url:
    raise RuntimeError(
        f"Database URL for Alembic target '{migration_target}' "
        "is not configured."
    )

print(f"Alembic migration target: {migration_target}")

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Alembic uses this metadata to detect model changes.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations without creating a database connection."""

    context.configure(
        url=migration_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using a live database connection."""

    connectable = create_engine(
        migration_database_url,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
