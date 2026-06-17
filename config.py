import os
from dotenv import load_dotenv

# Load .env relative to this file so the app works regardless of CWD.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///akhlak.db"
    )
    # Supavisor transaction pooler is incompatible with SQLAlchemy's own
    # connection pooling + prepared statements, so we keep connections short.
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }
