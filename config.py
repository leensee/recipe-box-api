import os
class Config:
    DEBUG = False
    DATABASE_URL = os.environ.get("DATABASE_URL", "recipes.db")
class DevelopmentConfig(Config):
    DEBUG = True
class ProductionConfig(Config):
    DEBUG = False

class TestingConfig(Config):
    TESTING = True
    DATABASE_URL = "recipes_test.db"