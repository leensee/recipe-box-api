import os
from dotenv import load_dotenv # pyright: ignore[reportMissingImports]

load_dotenv()


class Config:
    DEBUG = False
    TESTING = False
    DATABASE_URL = os.environ.get("DATABASE_URL")
    JWT_SECRET = os.environ.get("JWT_SECRET")
    CACHE_TYPE = os.environ.get("CACHE_TYPE", "SimpleCache")
    CACHE_REDIS_URL = os.environ.get("REDIS_URL")
    CACHE_DEFAULT_TIMEOUT = 60
    RATELIMIT_STORAGE_URI = os.environ.get("REDIS_URL", "memory://")
    RATELIMIT_STRATEGY = "fixed-window"
    RATELIMIT_HEADERS_ENABLED = True
    PARTNER_URL = os.environ.get("PARTNER_URL", "http://localhost:5001")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    pass


class TestingConfig(Config):
    TESTING = True
    DATABASE_URL = "recipes_test.db"
    JWT_SECRET = "testing-only-secret-never-used-in-production"
    RATELIMIT_ENABLED = False

CONFIGS = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
DEFAULT_CONFIG = os.environ.get("APP_ENV", "production")