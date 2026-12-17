# SQLAlchemy's database connector
from sqlalchemy import create_engine

# The database address comes from the settings
from app.core.config import settings

# One shared connection pool; pool_pre_ping replaces dead connections before use
engine = create_engine(settings.database_url, pool_pre_ping=True)