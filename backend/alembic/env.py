from alembic import context

from app.db import engine
from app.models import Base

# Use the app's own engine, so migrations always target the same database as the API.
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
