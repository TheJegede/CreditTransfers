from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://credituser:creditpass@localhost:5432/creditdb"
    sync_database_url: str = "postgresql+psycopg2://credituser:creditpass@localhost:5432/creditdb"
    redis_url: str = "redis://localhost:6379/0"

    minio_endpoint: str = "localhost:9000"
    minio_root_user: str = "minioadmin"
    minio_root_password: str = "minioadmin"
    minio_bucket: str = "transcripts"

    anthropic_api_key: str = ""
    tesseract_cmd: str = ""  # full path, if tesseract is not on PATH

    # Confidence routing thresholds (ADR-003)
    threshold_auto_approve: float = 0.90
    threshold_evaluator_queue: float = 0.75
    threshold_faculty_queue: float = 0.55


settings = Settings()
