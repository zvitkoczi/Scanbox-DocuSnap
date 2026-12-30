from sqlmodel import Session, SQLModel, create_engine

from .config import get_settings

_settings = get_settings()
_engine = create_engine(f"sqlite:///{_settings.db_path}", connect_args={"check_same_thread": False})


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(_engine)


def get_session():
    with Session(_engine) as session:
        yield session
