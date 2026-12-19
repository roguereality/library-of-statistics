from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.core.db import Base
from app.models import tables  # noqa: F401  (registers models on Base.metadata)

config = context.config
target_metadata = Base.metadata
url = get_settings().database_url  # one source of truth: the same DATABASE_URL the app uses


def run_migrations_offline() -> None:
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
