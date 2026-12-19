import os
from dotenv import load_dotenv # pyright: ignore[reportMissingImports]

load_dotenv()


class Config:
    DEBUG = False
    TESTING = False
    DATABASE_URL = os.environ.get("DATABASE_URL")
    JWT_SECRET = os.environ.get("JWT_SECRET")


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///../instance/recipes.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class ProductionConfig(Config):
    pass


class TestingConfig(Config):
    TESTING = True
    DATABASE_URL = "recipes_test.db"
    JWT_SECRET = "testing-only-secret-never-used-in-production"


CONFIGS = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
DEFAULT_CONFIG = os.environ.get("APP_ENV", "production")