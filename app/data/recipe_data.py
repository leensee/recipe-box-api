from app.db import get_db

def get_recipe_by_id(recipe_id):
    db = get_db()
    recipe = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    return recipe

def update_recipe_row(recipe_id, fields, values):
    db = get_db()
    db.execute(
        f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?",
        values + [recipe_id],
    )
    db.commit()

def insert_recipe(data, user_id):
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO recipes (title, ingredients, instructions, is_public, owner_id)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            data["title"],
            data["ingredients"],
            data.get("instructions", ""),
            1 if data.get("is_public", True) else 0,
            user_id,
        ),
    )
    db.commit()
    return cursor.lastrowid

def delete_recipe_row(recipe_id):
    db = get_db()
    db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()

def list_public_recipes():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM recipes WHERE is_public = 1 ORDER BY id"
    ).fetchall()
    return rows

def list_all_recipes_for_admin():
    db = get_db()
    rows = db.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    return rows

def list_recipes_for_user(user_id):
    db = get_db()
    rows = db.execute(
        """
        SELECT * FROM recipes
        WHERE is_public = 1 OR owner_id = ?
        ORDER BY id
        """,
        (user_id,),
    ).fetchall()
    return rows

def list_recipes_owned_by_user(user_id):
    db = get_db()
    rows = db.execute(
        """
        SELECT * FROM recipes 
        WHERE owner_id = ? 
        ORDER BY id
        """,
        (user_id,)
    ).fetchall()
    return rows