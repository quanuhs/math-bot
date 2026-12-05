from contextlib import contextmanager

from sqlalchemy import create_engine, inspect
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
    due_at = next(
        column
        for column in inspect(engine).get_columns("assignments")
        if column["name"] == "due_at"
    )
    if due_at["nullable"]:
        return

    if engine.dialect.name == "sqlite":
        _make_sqlite_due_date_nullable(engine)
    elif engine.dialect.name in ("mysql", "mariadb"):
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE assignments MODIFY due_at DATETIME NULL"
            )
    else:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE assignments ALTER COLUMN due_at DROP NOT NULL"
            )


def _make_sqlite_due_date_nullable(engine):
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        try:
            with connection.begin():
                connection.exec_driver_sql(
                    """
                    CREATE TABLE assignments_new (
                        id INTEGER NOT NULL PRIMARY KEY,
                        group_code VARCHAR(80) NOT NULL
                            REFERENCES class_groups (code),
                        task_id INTEGER NOT NULL
                            REFERENCES class_tasks (id),
                        due_at DATETIME,
                        CONSTRAINT uq_assignment_group_task
                            UNIQUE (group_code, task_id)
                    )
                    """
                )
                connection.exec_driver_sql(
                    """
                    INSERT INTO assignments_new (id, group_code, task_id, due_at)
                    SELECT id, group_code, task_id, due_at FROM assignments
                    """
                )
                connection.exec_driver_sql("DROP TABLE assignments")
                connection.exec_driver_sql(
                    "ALTER TABLE assignments_new RENAME TO assignments"
                )
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()


@contextmanager
def session_scope(session_factory):
    session = session_factory()
    try:
        with session.begin():
            yield session
    finally:
        session.close()
