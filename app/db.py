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

def init_db(app):
    with app.app_context():
        db = get_db()
        SCHEMA = """
            CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL UNIQUE,
            ingredients TEXT NOT NULL,
            instructions TEXT NOT NULL DEFAULT '',
            is_public INTEGER NOT NULL DEFAULT 1,
            owner_id INTEGER
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'
        );

        CREATE UNIQUE INDEX IF NOT EXISTS users_username_nocase
            ON users (username COLLATE NOCASE);
        CREATE UNIQUE INDEX IF NOT EXISTS users_email_nocase
            ON users (email COLLATE NOCASE);
        """

        SEED = [
            (
                "Shakshuka",
                "eggs, tomatoes, peppers, onion, cumin, paprika",
                "Simmer the sauce, crack in the eggs, cover until just set.",
                1,
            ),
            (
                "Overnight oats",
                "rolled oats, milk, yogurt, chia seeds, honey",
                "Stir everything together and refrigerate overnight.",
                1,
            ),
            (
                "Secret family hot sauce",
                "habaneros, garlic, vinegar, a secret ingredient",
                "If we wrote it down here, it wouldn't be a secret.",
                0,
            ),
        ]

        db.executescript(SCHEMA)
        has_owner = db.execute(
            "PRAGMA table_info(recipes)"
        ).fetchall()
        owner_column_present = any(col[1] == "owner_id" for col in has_owner)
        if not owner_column_present:
            db.execute("ALTER TABLE recipes ADD COLUMN owner_id INTEGER;")
            db.commit()
        user_columns = db.execute("PRAGMA table_info(users)").fetchall()
        role_column_present = any(col[1] == "role" for col in user_columns)
        if not role_column_present:
            db.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user';"
            )
        db.commit()
        existing = db.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        if existing == 0:
            db.executemany(
                "INSERT INTO recipes (title, ingredients, instructions, is_public)"
                " VALUES (?, ?, ?, ?)",
                SEED,
            )
            db.commit()
            print(f"Created recipes.db and seeded {len(SEED)} recipes.")
        else:
            print(
                "Schema up to date (tables, columns, and indexes); "
                f"recipes.db already has {existing} recipes."
            )
