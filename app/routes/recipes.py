from flask import Blueprint, jsonify, request, g
from app import get_db, load_authenticated_identity, auth_error_response, recipe_to_dict, can_modify_recipe, require_auth, RECIPE_FIELDS_ERROR
import sqlite3

recipes_bp = Blueprint("recipes", __name__)

@recipes_bp.get("/recipes")
def list_recipes():
    db = get_db()
    if "Authorization" not in request.headers:
        rows = db.execute(
            "SELECT * FROM recipes WHERE is_public = 1 ORDER BY id"
        ).fetchall()
        return jsonify([recipe_to_dict(r) for r in rows])
    user_id, role, error = load_authenticated_identity()
    if error:
        return auth_error_response(*error)
    if role == "admin":
        rows = db.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    else:
        rows = db.execute(
            """
            SELECT * FROM recipes
            WHERE is_public = 1 OR owner_id = ?
            ORDER BY id
            """,
            (user_id,),
        ).fetchall()
    return jsonify([recipe_to_dict(r) for r in rows])

@recipes_bp.get("/recipes/<int:recipe_id>")
def get_recipe(recipe_id):
    db = get_db()
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if row is None:
        return jsonify({"error": "Recipe not found"}), 404
    if row["is_public"] == 1:
        return jsonify(recipe_to_dict(row))
    user_id, role, error = load_authenticated_identity()
    if error:
        return auth_error_response(*error)
    if not can_modify_recipe(user_id, role, row):
        return jsonify(
            {"error": "You do not have permission to view this recipe"}
        ), 403
    return jsonify(recipe_to_dict(row))

@recipes_bp.post("/recipes")
@require_auth
def create_recipe():
    user_id = g.current_user_id
    data = request.get_json(silent=True)
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("title"), str)
        or not isinstance(data.get("ingredients"), str)
        or not isinstance(data.get("instructions", ""), str)
        or not data["title"]
        or not data["ingredients"]
    ):
        return jsonify({"error": RECIPE_FIELDS_ERROR}), 400
    db = get_db()
    try:
        cursor = db.execute(
            """
            INSERT INTO recipes (
            title, ingredients, instructions, is_public, owner_id
            )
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
    except sqlite3.IntegrityError:
        return jsonify({
            "error": "A recipe with that title already exists"
        }), 409
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (cursor.lastrowid,)
    ).fetchone()
    return jsonify(recipe_to_dict(row)), 201

@recipes_bp.patch("/recipes/<int:recipe_id>")
@require_auth
def update_recipe(recipe_id):
    user_id = g.current_user_id
    role = g.current_user_role
    db = get_db()
    recipe = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to modify this recipe"}
            ), 403
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "A JSON body is required"}), 400
    fields, values = [], []
    for column in ("title", "ingredients", "instructions"):
        if column in data:
            value = data[column]
            if not isinstance(value, str) or (
                column != "instructions" and not value
            ):
                return jsonify({"error": RECIPE_FIELDS_ERROR}), 400
            fields.append(f"{column} = ?")
            values.append(value)
    if "is_public" in data:
        fields.append("is_public = ?")
        values.append(1 if data["is_public"] else 0)
    if not fields:
        return jsonify({"error": "Nothing to update"}), 400
    values.append(recipe_id)
    try:
        cursor = db.execute(
            f"UPDATE recipes SET {', '.join(fields)} WHERE id = ?", values
        )
        db.commit()
    except sqlite3.IntegrityError:
        return jsonify({
            "error": "A recipe with that title already exists"
        }), 409
    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    return jsonify(recipe_to_dict(row))

@recipes_bp.delete("/recipes/<int:recipe_id>")
@require_auth
def delete_recipe(recipe_id):
    user_id = g.current_user_id
    role = g.current_user_role
    db = get_db()
    recipe = db.execute(
        "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
    ).fetchone()
    if recipe is None:
        return jsonify({"error": "Recipe not found"}), 404
    if not can_modify_recipe(user_id, role, recipe):
        return jsonify(
            {"error": "You do not have permission to delete this recipe"}
        ), 403
    db.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    db.commit()
    return "", 204
