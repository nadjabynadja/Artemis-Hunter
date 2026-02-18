"""Tests for the FastAPI application and routes."""

import asyncio
import os
import tempfile
import shutil
from unittest.mock import patch, AsyncMock

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.graph.client import KuzuClient
from backend.graph.writer import GraphWriter
from backend.audit.logger import AuditLogger
from backend.ontology.schema import ExtractedEntity


@pytest.fixture
def test_app():
    """Create a test client with temporary databases."""
    parent_dir = tempfile.mkdtemp(prefix="artemis_test_")
    kuzu_dir = os.path.join(parent_dir, "kuzu_db")
    _, sqlite_path = tempfile.mkstemp(suffix=".db")

    kuzu_client = KuzuClient(kuzu_dir)
    kuzu_client.initialize_schema()
    app.state.kuzu = kuzu_client

    audit = AuditLogger(sqlite_path)
    audit.initialize()
    app.state.audit = audit

    client = TestClient(app, raise_server_exceptions=False)
    yield client, kuzu_client, audit

    shutil.rmtree(parent_dir, ignore_errors=True)
    os.unlink(sqlite_path)


class TestHealthEndpoint:
    def test_health_check(self, test_app):
        client, _, _ = test_app
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "artemis-hunter"


class TestGraphEndpoints:
    def test_search_entities_empty(self, test_app):
        client, _, _ = test_app
        response = client.get("/graph/search?q=test")
        assert response.status_code == 200
        data = response.json()
        assert data["results"] == []
        assert data["count"] == 0

    def test_search_entities_with_results(self, test_app):
        client, kuzu, _ = test_app
        writer = GraphWriter(kuzu)
        writer.upsert_entity(ExtractedEntity(
            name="Test Person", entity_type="Person", confidence=0.9
        ))

        response = client.get("/graph/search?q=Test")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] >= 1

    def test_search_with_type_filter(self, test_app):
        client, kuzu, _ = test_app
        writer = GraphWriter(kuzu)
        writer.upsert_entity(ExtractedEntity(
            name="TestOrg", entity_type="Organization", confidence=0.9
        ))

        response = client.get("/graph/search?q=TestOrg&entity_type=Organization")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1

    def test_get_entity_not_found(self, test_app):
        client, _, _ = test_app
        response = client.get("/graph/entity/Person/nonexistent")
        assert response.status_code == 404

    def test_get_entity_success(self, test_app):
        client, kuzu, _ = test_app
        writer = GraphWriter(kuzu)
        entity = ExtractedEntity(
            name="Found Person", entity_type="Person", confidence=0.9
        )
        writer.upsert_entity(entity)

        response = client.get(f"/graph/entity/Person/{entity.id}")
        assert response.status_code == 200

    def test_search_requires_query(self, test_app):
        client, _, _ = test_app
        response = client.get("/graph/search")
        assert response.status_code == 422  # Validation error


class TestAuditEndpoints:
    def test_get_empty_query_log(self, test_app):
        client, _, _ = test_app
        response = client.get("/audit/queries")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_query_log_with_entries(self, test_app):
        client, _, audit = test_app
        audit.log_query("q1", "analyst_1", "Test query")
        response = client.get("/audit/queries")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1

    def test_get_ingest_log(self, test_app):
        client, _, audit = test_app
        audit.log_ingest("doc1", "https://example.com", status="success")
        response = client.get("/audit/ingest")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1


class TestIngestEndpoints:
    def test_ingest_document_no_input(self, test_app):
        client, _, _ = test_app
        response = client.post("/ingest/document", json={})
        assert response.status_code == 400

    @patch("backend.api.routes.ingest.DocumentIngester")
    def test_ingest_document_text(self, mock_ingester_cls, test_app):
        from backend.ingest.base import IngestResult
        mock_instance = mock_ingester_cls.return_value
        mock_instance.ingest_raw_text = AsyncMock(return_value=IngestResult(
            document_id="doc123",
            source="direct_upload",
            title="Test",
            text="content",
        ))

        client, _, _ = test_app
        response = client.post("/ingest/document", json={
            "text": "Some text content",
            "title": "Test Document",
        })
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
