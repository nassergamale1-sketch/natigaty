import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

_database_url = os.getenv("DATABASE_URL", "postgresql+asyncpg://thanaweya:thanaweya@db:5432/thanaweya")
DATABASE_URL = _database_url.replace("postgresql://", "postgresql+asyncpg://", 1)
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
TOTAL_MAX_DEGREE = float(os.getenv("TOTAL_MAX_DEGREE", "320"))
CACHE_TTL = int(os.getenv("RESULT_CACHE_TTL", "600"))
CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "http://localhost,http://localhost:3000").split(",") if origin.strip()]
TRUSTED_HOSTS = [host.strip() for host in os.getenv("TRUSTED_HOSTS", "localhost,127.0.0.1").split(",") if host.strip()]
