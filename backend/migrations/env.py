from alembic import context

from app.core.config import Settings
from app.core.db import Base, create_db_engine

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_db_engine(Settings())
    if engine is None:
        raise SystemExit("Cần đặt DATABASE_URL để chạy migration.")
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection, target_metadata=Base.metadata, compare_type=True
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
