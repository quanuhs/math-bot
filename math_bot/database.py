from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from .models import Base


def build_database(database_url):
    url = make_url(database_url)
    if url.drivername == "mysql":
        url = url.set(drivername="mysql+pymysql")
    if url.drivername.startswith("mysql"):
        query = dict(url.query)
        query.pop("reconnect", None)
        url = url.set(query=query)
    engine = create_engine(url, pool_pre_ping=True, future=True)
    return engine, sessionmaker(bind=engine, expire_on_commit=False, future=True)


def initialize_database(engine):
    Base.metadata.create_all(engine)


@contextmanager
def session_scope(session_factory):
    session = session_factory()
    try:
        with session.begin():
            yield session
    finally:
        session.close()
