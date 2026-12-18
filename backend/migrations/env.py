from alembic import context
from sqlalchemy import make_url

from app.core.config import Settings
from app.core.db import Base, create_db_engine
from app.modules.mo_chuoi import models as documents  # noqa: F401
from app.modules.quan_tri.ai import storage  # noqa: F401
from app.modules.quan_tri.classification import models as classification_models  # noqa: F401
from app.modules.quan_tri.pipeline import tables  # noqa: F401
from app.platform import models  # noqa: F401

if context.is_offline_mode():
    context.configure(dialect_name="postgresql", target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
else:
    settings = Settings()
    if "test" in context.get_x_argument():
        if not settings.test_database_url:
            raise SystemExit("Cần đặt TEST_DATABASE_URL để chạy kiểm thử.")
        target = make_url(settings.test_database_url.get_secret_value())
        if (
            target.host not in {"127.0.0.1", "::1"}
            or target.query
            or target.database != "thientien_test"
        ):
            raise SystemExit("Chỉ chạy migration thử nghiệm trên thientien_test qua loopback.")
        settings.database_url = settings.test_database_url
    engine = create_db_engine(settings)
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
