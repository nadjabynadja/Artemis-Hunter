"""Tests for application configuration."""

from backend.config import Settings


class TestSettings:
    def test_default_values(self):
        s = Settings(anthropic_api_key="test-key")
        assert s.kafka_bootstrap_servers == "localhost:9092"
        assert s.kuzu_db_path == "./data/kuzu_db"
        assert s.sqlite_db_path == "./data/audit.db"
        assert s.api_host == "0.0.0.0"
        assert s.api_port == 8000
        assert s.playwright_headless is True
        assert s.log_level == "INFO"
        assert s.reasoning_model == "claude-sonnet-4-5"
        assert s.extraction_model == "claude-haiku-4-5-20251001"

    def test_custom_values(self):
        s = Settings(
            anthropic_api_key="key",
            kafka_bootstrap_servers="kafka:9093",
            kuzu_db_path="/custom/path",
            api_port=9000,
        )
        assert s.kafka_bootstrap_servers == "kafka:9093"
        assert s.kuzu_db_path == "/custom/path"
        assert s.api_port == 9000
