from pydantic_settings import BaseSettings
import os

class Settings(BaseSettings):
    APP_VERSION: str = "0.1.0"
    DATABASE_URL: str = os.getenv("DATABASE_URL")
    DB_POOL_SIZE: int = 40
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: float = 30.0
    REDIS_URL: str = os.getenv("REDIS_URL")
    REDIS_MAX_CONNECTIONS: int = 50
    # admin token for simple admin endpoints (override via env in production)
    ADMIN_TOKEN: str = os.getenv("ADMIN_TOKEN", "changeme")

settings = Settings()
