from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import database_url


@lru_cache
def get_sessionmaker() -> sessionmaker:
    # lazy, so importing the app never needs a database
    engine = create_engine(database_url(), pool_pre_ping=True)
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    with get_sessionmaker()() as session:
        yield session
