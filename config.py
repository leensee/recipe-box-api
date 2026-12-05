class Config:
    DEBUG = False
    DATABASE_URL = "sqlite:///recipes.db"

class DevelopmentConfig(Config):
    DEBUG = True
    DATABASE_URL = "sqlite:///recipes_dev.db"

class ProductionConfig(Config):
    DEBUG = False
    DATABASE_URL = "sqlite:///recipes_prod.db"