from cerberus.database.session import create_db_and_tables


def create_table() -> None:
    create_db_and_tables()


__all__ = ["create_table"]