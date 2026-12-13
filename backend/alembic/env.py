from alembic import context
from app.config import settings
from app.db import Base, engine
import app.models
context.config.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("%", "%%"))
if context.is_offline_mode():
    context.configure(url=settings.DATABASE_URL, target_metadata=Base.metadata); context.run_migrations()
else:
    with engine.connect() as c:
        context.configure(connection=c, target_metadata=Base.metadata)
        with context.begin_transaction(): context.run_migrations()
