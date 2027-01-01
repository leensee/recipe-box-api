import os
from flask import Flask, jsonify
from config import CONFIGS, DEFAULT_CONFIG
from app import extensions


def create_app(config_name=None, overrides=None):
    config_name = config_name or DEFAULT_CONFIG
    if config_name not in CONFIGS:
        raise ValueError(f"Unknown config: {config_name!r}")

    app = Flask(__name__)
    app.config.from_object(CONFIGS[config_name])
    if overrides:
        app.config.update(overrides)

    for setting in ("JWT_SECRET", "DATABASE_URL"):
        if not app.config[setting]:
            raise RuntimeError(f"{setting} is not set")
    path = os.path.abspath(app.config["DATABASE_URL"])
    app.config["DATABASE_URL"] = path
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{path}"
    
    extensions.db.init_app(app)

    extensions.migrate.init_app(app, extensions.db) 

    extensions.cache.init_app(app)

    extensions.limiter.init_app(app)

    @app.errorhandler(429)
    def too_many_requests(_error):
        return jsonify({"error": "Too many requests. Please try again later."}), 429
    
    from app.seed import seed_command
    app.cli.add_command(seed_command)

    @app.get("/")
    def hello():
        return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})

    from app.routes.recipes import recipes_bp
    app.register_blueprint(recipes_bp)

    from app.routes.auth import auth_bp
    app.register_blueprint(auth_bp)

    from app.routes.reviews import reviews_bp
    app.register_blueprint(reviews_bp)

    from app.routes.details import details_bp
    app.register_blueprint(details_bp)
    
    return app