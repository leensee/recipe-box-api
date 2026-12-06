import os
import sqlite3
import jwt  # pyright: ignore[reportMissingImports]
from flask import Flask, g, jsonify, request, current_app
from security_utils import hash_password, verify_password, DUMMY_HASH
from dotenv import load_dotenv # pyright: ignore[reportMissingImports]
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

    from app.routes.recipes import recipes_bp
    app.register_blueprint(recipes_bp)

    from app.routes.auth import auth_bp
    app.register_blueprint(auth_bp)

    return app