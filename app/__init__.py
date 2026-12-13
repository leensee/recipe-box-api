import os
import sqlite3
import jwt  # pyright: ignore[reportMissingImports]
from flask import Flask, app, g, jsonify, request, current_app
from security_utils import hash_password, verify_password, DUMMY_HASH
from dotenv import load_dotenv # pyright: ignore[reportMissingImports]
from config import Config, DevelopmentConfig, ProductionConfig, TestingConfig
from app.middleware import load_authenticated_identity, auth_error_response, can_modify_recipe, require_auth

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


def create_app(config_name="development"):
    app = Flask(__name__)

    config_classes = {
        "development": DevelopmentConfig,
        "production": ProductionConfig,
        "testing": TestingConfig,
    }

    config_class = config_classes.get(config_name, Config)
    app.config.from_object(config_class)

    from app.db import close_db, init_db
    app.teardown_appcontext(close_db)
    init_db(app)

    @app.get("/")
    def hello():
        return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})

    from app.routes.recipes import recipes_bp
    app.register_blueprint(recipes_bp)

    from app.routes.auth import auth_bp
    app.register_blueprint(auth_bp)

    return app