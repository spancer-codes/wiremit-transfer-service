import os

from dotenv import load_dotenv

# Without Docker, settings are read from a .env file in the project folder.
# (Under Docker there is no .env in the image; docker-compose passes the settings in instead.)
load_dotenv()


def database_url() -> str:
    """Built from environment variables; nothing is hard-coded."""
    url = os.getenv("DATABASE_URL")   # optional: one full connection string (e.g. a hosted database)
    if url:
        # providers give "postgres://" or "postgresql://"; SQLAlchemy needs the driver name added
        url = url.replace("postgres://", "postgresql://", 1)
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    user = os.getenv("DB_USER", "wiremit")
    password = os.getenv("DB_PASSWORD", "")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    name = os.getenv("DB_NAME", "wiremit")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"
