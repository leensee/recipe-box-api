from app.db import get_db

def get_user_by_username(username):
    db = get_db()
    user = db.execute(
            """
            SELECT id, username, password_hash, role
            FROM users
            WHERE username = ? COLLATE NOCASE
            """,
            (username,),
    ).fetchone()
    return user

def insert_user(username, email, password_hash):
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO users (username, email, password_hash)
        VALUES (?, ?, ?)
        """,
        (username, email, password_hash),
    )
    db.commit()
    new_user_id = cursor.lastrowid
    return new_user_id
    