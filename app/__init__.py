from flask import Flask, jsonify
from config import CONFIGS, DEFAULT_CONFIG
from app.extensions import db

def create_app(config_name=None):
    config_name = config_name or DEFAULT_CONFIG
    if config_name not in CONFIGS:
        raise ValueError(f"Unknown config: {config_name!r}")

    app = Flask(__name__)
    app.config.from_object(CONFIGS[config_name])

    for setting in ("JWT_SECRET", "DATABASE_URL"):
        if not app.config[setting]:
            raise RuntimeError(f"{setting} is not set")

    db.init_app(app)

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