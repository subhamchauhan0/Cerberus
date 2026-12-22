from pathlib import Path

from sqlalchemy.engine import Engine
from sqlmodel import SQLModel, create_engine

from cerberus.core.config import PROJECT_ROOT, settings
from cerberus.database import models  # noqa: F401


def create_database_engine() -> Engine:
    db_path = Path(settings.scan_db_path)
    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)

    return create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )


engine = create_database_engine()


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


__all__ = ["engine", "create_db_and_tables"]