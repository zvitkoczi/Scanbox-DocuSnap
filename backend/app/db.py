from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select

from .config import get_settings
from .models import Category

_settings = get_settings()
_engine = create_engine(f"sqlite:///{_settings.db_path}", connect_args={"check_same_thread": False})

_DEFAULT_FOR_NEW_COLUMN = {
    "archived": "0",
}

_DEFAULT_CATEGORIES = ["számla", "hivatalos levél", "biztosítás", "reklám", "egyéb"]


def _migrate_missing_columns() -> None:
    """Adds columns that exist on a model but not yet on its table.

    SQLModel's create_all only creates missing *tables*, not missing columns
    on tables that already exist - so when a field is added to a model after
    the database file was first created, it has to be migrated in by hand.
    There's no real data yet and no Alembic setup for this single-user app,
    so a minimal ALTER TABLE ADD COLUMN pass (with a backfilled default for
    existing rows) is enough.
    """
    with _engine.connect() as conn:
        for table_name, table in SQLModel.metadata.tables.items():
            existing = {
                row[1] for row in conn.execute(text(f'PRAGMA table_info("{table_name}")'))
            }
            for column in table.columns:
                if column.name in existing:
                    continue
                col_type = column.type.compile(_engine.dialect)
                conn.execute(text(f'ALTER TABLE "{table_name}" ADD COLUMN "{column.name}" {col_type}'))
                default = _DEFAULT_FOR_NEW_COLUMN.get(column.name)
                if default is not None:
                    conn.execute(text(f'UPDATE "{table_name}" SET "{column.name}" = {default}'))
        conn.commit()


def _seed_default_categories() -> None:
    with Session(_engine) as session:
        if session.exec(select(Category)).first() is not None:
            return
        for name in _DEFAULT_CATEGORIES:
            session.add(Category(name=name))
        session.commit()


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(_engine)
    _migrate_missing_columns()
    _seed_default_categories()


def get_session():
    with Session(_engine) as session:
        yield session
