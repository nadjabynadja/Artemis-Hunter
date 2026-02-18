"""Tests for the audit logger."""

import os
import tempfile

import pytest

from backend.audit.logger import AuditLogger


@pytest.fixture
def audit_logger():
    """Create an AuditLogger with a temporary database."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    logger = AuditLogger(path)
    logger.initialize()
    yield logger
    os.unlink(path)


class TestAuditLogger:
    def test_initialize(self, audit_logger):
        """Tables should be created on init."""
        rows = audit_logger.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = {row["name"] for row in rows}
        assert "query_log" in table_names
        assert "ingest_log" in table_names
        assert "api_access_log" in table_names

    def test_log_query(self, audit_logger):
        audit_logger.log_query(
            query_id="q1",
            analyst_id="analyst_1",
            query_text="Who is connected to X?",
            response_text="Based on the graph...",
            confidence="HIGH",
            entities_referenced=["e1", "e2"],
            documents_cited=["d1"],
        )
        logs = audit_logger.get_query_log()
        assert len(logs) == 1
        assert logs[0]["query_id"] == "q1"
        assert logs[0]["analyst_id"] == "analyst_1"
        assert logs[0]["confidence"] == "HIGH"

    def test_log_query_with_analyst_filter(self, audit_logger):
        audit_logger.log_query("q1", "analyst_a", "Query 1")
        audit_logger.log_query("q2", "analyst_b", "Query 2")
        audit_logger.log_query("q3", "analyst_a", "Query 3")

        logs_a = audit_logger.get_query_log(analyst_id="analyst_a")
        assert len(logs_a) == 2

        logs_b = audit_logger.get_query_log(analyst_id="analyst_b")
        assert len(logs_b) == 1

    def test_log_ingest(self, audit_logger):
        audit_logger.log_ingest(
            document_id="doc1",
            source="https://example.com",
            title="Test Doc",
            status="success",
        )
        logs = audit_logger.get_ingest_log()
        assert len(logs) == 1
        assert logs[0]["document_id"] == "doc1"
        assert logs[0]["status"] == "success"

    def test_log_ingest_error(self, audit_logger):
        audit_logger.log_ingest(
            document_id="doc2",
            source="bad_url",
            status="error",
            error="Connection refused",
        )
        logs = audit_logger.get_ingest_log()
        assert len(logs) == 1
        assert logs[0]["status"] == "error"
        assert logs[0]["error"] == "Connection refused"

    def test_log_api_access(self, audit_logger):
        audit_logger.log_api_access(
            method="GET",
            path="/health",
            status_code=200,
            analyst_id="analyst_1",
        )
        # Verify directly from SQLite
        rows = audit_logger.conn.execute(
            "SELECT * FROM api_access_log"
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["method"] == "GET"

    def test_log_ordering(self, audit_logger):
        """Logs should be returned in reverse chronological order."""
        for i in range(5):
            audit_logger.log_ingest(
                document_id=f"doc{i}",
                source=f"source{i}",
                status="success",
            )
        logs = audit_logger.get_ingest_log(limit=3)
        assert len(logs) == 3
        # Latest should be first
        assert logs[0]["document_id"] == "doc4"

    def test_limit_parameter(self, audit_logger):
        for i in range(10):
            audit_logger.log_query(f"q{i}", "analyst", f"Query {i}")
        logs = audit_logger.get_query_log(limit=5)
        assert len(logs) == 5
