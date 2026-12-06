import os
class Config:
    DEBUG = False
    DATABASE_URL = os.environ.get("DATABASE_URL")
class DevelopmentConfig(Config):
    DEBUG = True
class ProductionConfig(Config):
    DEBUG = False