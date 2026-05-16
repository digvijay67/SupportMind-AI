from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    database_url: str = Field(..., env="DATABASE_URL")
    redis_url: str = Field("redis://localhost:6379/0", env="REDIS_URL")
    chromadb_host: str = Field("localhost", env="CHROMADB_HOST")
    chromadb_port: int = Field(8001, env="CHROMADB_PORT")
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    webhook_secret: str = Field(..., env="WEBHOOK_SECRET")
    celery_broker_url: str = Field("redis://localhost:6379/1", env="CELERY_BROKER_URL")
    celery_result_backend: str = Field("redis://localhost:6379/2", env="CELERY_RESULT_BACKEND")

    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k_chunks: int = 5
    cache_ttl: int = 3600
    memory_ttl: int = 1800

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
