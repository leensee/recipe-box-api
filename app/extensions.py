import sqlite3
from flask_sqlalchemy import SQLAlchemy # pyright: ignore[reportMissingImports]
from sqlalchemy import event
from sqlalchemy.engine import Engine
from flask_migrate import Migrate
from flask_caching import Cache
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
cache = Cache()
limiter = Limiter(key_func=get_remote_address)

def include_object(_obj, name, type_, _reflected, compare_to):
    if type_ == "index" and name.endswith("_nocase"):
        return False
    if type_ == "column" and name == "id" and compare_to is not None:
        return False
    return True

migrate = Migrate(include_object=include_object, render_as_batch=True)

@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, _connection_record):
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()
