"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Global application settings."""

    # Anthropic
    anthropic_api_key: str = ""

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"

    # Kuzu
    kuzu_db_path: str = "./data/kuzu_db"

    # SQLite
    sqlite_db_path: str = "./data/audit.db"

    # FastAPI
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Playwright
    playwright_headless: bool = True

    # Logging
    log_level: str = "INFO"

    # Claude models
    reasoning_model: str = "claude-sonnet-4-5"
    extraction_model: str = "claude-haiku-4-5-20251001"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
