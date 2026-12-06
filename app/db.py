from flask import g, current_app
import sqlite3

def get_db():
    if "db" not in g:
        db_url = current_app.config["DATABASE_URL"]
        g.db = sqlite3.connect(db_url)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()