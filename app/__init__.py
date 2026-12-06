import os
import sqlite3
import jwt  # pyright: ignore[reportMissingImports]
from flask import Flask, g, jsonify, request, current_app
from security_utils import hash_password, verify_password, DUMMY_HASH
from dotenv import load_dotenv # pyright: ignore[reportMissingImports]
from datetime import datetime, timedelta, timezone
from functools import wraps
from config import Config, DevelopmentConfig, ProductionConfig

load_dotenv()

JWT_SECRET = os.environ.get("JWT_SECRET")
if JWT_SECRET is None:
    raise RuntimeError("JWT_SECRET environment variable is not set")
if os.environ.get("DATABASE_URL") is None:
    raise RuntimeError("DATABASE_URL environment variable is not set")
RECIPE_FIELDS_ERROR = (
    "Title and ingredients must be non-empty strings; "
    "instructions must be a string"
)

def load_authenticated_identity():
    auth_header = request.headers.get("Authorization", "")
    parts = auth_header.split(" ")
    if len(parts) != 2 or parts[0] != "Bearer":
        return None, None, ("Missing or invalid Authorization header", None)
    token = parts[1]
    try:
        payload = jwt.decode(
            token,
            os.environ["JWT_SECRET"],
            algorithms=["HS256"],
        )
    except jwt.ExpiredSignatureError:
        return None, None, ("Token has expired", "invalid_token")
    except jwt.PyJWTError:
        return None, None, ("Invalid token", "invalid_token")
    user_id = payload.get("sub")
    role = payload.get("role")
    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None, None, ("Invalid user in token", "invalid_token")
    return user_id, role, None


def auth_error_response(message, error_code):
    challenge = 'Bearer realm="recipe-box-api"'
    if error_code:
        challenge += (
            f', error="{error_code}", error_description="{message}"'
        )
    response = jsonify({"error": message})
    response.status_code = 401
    response.headers["WWW-Authenticate"] = challenge
    return response


def can_modify_recipe(user_id, role, recipe):
    is_admin = (role == "admin")
    is_owner = (recipe["owner_id"] == user_id)
    return is_admin or is_owner


def require_auth(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        user_id, role, error = load_authenticated_identity()
        if error:
            return auth_error_response(*error)
        g.current_user_id = user_id
        g.current_user_role = role
        return f(*args, **kwargs)
    return wrapper


def get_db():
    if "db" not in g:
        db_url = current_app.config["DATABASE_URL"]
        g.db = sqlite3.connect(db_url)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }


def create_app(config_name="development"):
    app = Flask(__name__)

    config_classes = {
        "development": DevelopmentConfig,
        "production": ProductionConfig,
    }

    config_class = config_classes.get(config_name, Config)
    app.config.from_object(config_class)

    @app.teardown_appcontext
    def close_db(exception):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.get("/")
    def hello():
        return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})

    @app.get("/recipes")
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


    @app.get("/recipes/<int:recipe_id>")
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

    @app.post("/recipes")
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

    @app.patch("/recipes/<int:recipe_id>")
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


    @app.delete("/recipes/<int:recipe_id>")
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

    @app.post("/register")
    def register_user():
        data = request.get_json(silent=True)
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("username"), str)
            or not isinstance(data.get("email"), str)
            or not isinstance(data.get("password"), str)
            or not data["username"]
            or not data["email"]
            or not data["password"]
        ):
            return jsonify({
                "error": "Username, email, and password are required"
            }), 400
        db = get_db()

        username = data["username"]
        email = data["email"]
        password = data["password"]

        password_hash = hash_password(password)

        try:
            cursor = db.execute(
                """
                INSERT INTO users (username, email, password_hash)
                VALUES (?, ?, ?)
                """,
                (username, email, password_hash),
            )
            db.commit()
        except sqlite3.IntegrityError:
            return jsonify({"error": "Username or email already exists"}), 409

        new_user_id = cursor.lastrowid

        return jsonify({
            "id": new_user_id,
            "username": username,
            "email": email,
            }), 201


    @app.post("/login")
    def login():
        data = request.get_json(silent=True)
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("username"), str)
            or not isinstance(data.get("password"), str)
            or not data["username"]
            or not data["password"]
        ):
            return jsonify({"error": "Username and password are required"}), 400
        username = data["username"]
        password = data["password"]
        db = get_db()
        user = db.execute(
            """
            SELECT id, username, password_hash, role
            FROM users
            WHERE username = ? COLLATE NOCASE
            """,
            (username,),
        ).fetchone()
        if user:
            stored_hash = user["password_hash"]
        else:
            stored_hash = DUMMY_HASH

        password_ok = verify_password(stored_hash, password)

        if not user or not password_ok:
            return jsonify({"error": "Invalid username or password"}), 401

        payload = {
            "sub": str(user["id"]),
            "role": user["role"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
        token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")

        return jsonify({
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "token": token,
        }), 200


    return app