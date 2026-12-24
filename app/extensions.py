import sqlite3
from flask_sqlalchemy import SQLAlchemy # pyright: ignore[reportMissingImports]
from sqlalchemy import event
from sqlalchemy.engine import Engine


db = SQLAlchemy()

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, _connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()