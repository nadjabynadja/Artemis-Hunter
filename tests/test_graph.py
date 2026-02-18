"""Tests for the graph client, writer, and reader."""

import os
import shutil
import tempfile

import pytest

from backend.graph.client import KuzuClient
from backend.graph.writer import GraphWriter
from backend.graph.reader import GraphReader
from backend.ontology.schema import ExtractedEntity, ExtractedRelationship, RelationshipType


@pytest.fixture
def kuzu_dir():
    """Create a temporary path for the Kuzu database.

    Kuzu creates the directory itself, so we provide a path inside
    a temporary directory.
    """
    parent = tempfile.mkdtemp(prefix="artemis_test_")
    path = os.path.join(parent, "kuzu_db")
    yield path
    shutil.rmtree(parent, ignore_errors=True)


@pytest.fixture
def kuzu_client(kuzu_dir):
    """Create and initialize a KuzuClient for testing."""
    client = KuzuClient(kuzu_dir)
    client.initialize_schema()
    return client


@pytest.fixture
def writer(kuzu_client):
    return GraphWriter(kuzu_client)


@pytest.fixture
def reader(kuzu_client):
    return GraphReader(kuzu_client)


class TestKuzuClient:
    def test_initialize_schema(self, kuzu_client):
        """Schema initialization should succeed without errors."""
        # Running initialize again should be idempotent
        kuzu_client.initialize_schema()

    def test_execute_query(self, kuzu_client):
        """Should be able to execute basic queries."""
        result = kuzu_client.execute("RETURN 1 AS x")
        assert result.has_next()
        row = result.get_next()
        assert row[0] == 1


class TestGraphWriter:
    def test_upsert_person(self, writer, reader):
        entity = ExtractedEntity(
            name="Alice Johnson",
            entity_type="Person",
            confidence=0.9,
            source_document_id="doc1",
        )
        entity_id = writer.upsert_entity(entity)
        assert entity_id == entity.id

        # Verify it was written
        result = reader.search_entities("Alice", "Person")
        assert len(result) == 1
        assert result[0]["name"] == "Alice Johnson"

    def test_upsert_organization(self, writer, reader):
        entity = ExtractedEntity(
            name="Global Corp",
            entity_type="Organization",
            confidence=0.85,
        )
        writer.upsert_entity(entity)
        result = reader.search_entities("Global", "Organization")
        assert len(result) == 1

    def test_deduplication(self, writer, reader):
        """Upserting the same entity name+type should return existing ID."""
        e1 = ExtractedEntity(name="Bob Smith", entity_type="Person", confidence=0.9)
        e2 = ExtractedEntity(name="Bob Smith", entity_type="Person", confidence=0.8)

        id1 = writer.upsert_entity(e1)
        id2 = writer.upsert_entity(e2)

        assert id1 == e1.id
        assert id2 == id1  # Should return existing ID

        results = reader.search_entities("Bob Smith", "Person")
        assert len(results) == 1

    def test_write_document(self, writer, reader):
        writer.write_document(
            doc_id="doc123",
            title="Test Report",
            source_url="https://example.com",
            raw_text="Some content here",
        )
        doc = reader.get_document("doc123")
        assert doc is not None

    def test_create_relationship(self, writer, kuzu_client):
        # Create two entities first
        person = ExtractedEntity(
            name="Charlie", entity_type="Person", confidence=0.9
        )
        org = ExtractedEntity(
            name="Widgets Inc", entity_type="Organization", confidence=0.85
        )
        writer.upsert_entity(person)
        writer.upsert_entity(org)

        # Create relationship
        rel = ExtractedRelationship(
            source_entity_id=person.id,
            target_entity_id=org.id,
            relationship_type=RelationshipType.MEMBER_OF,
            confidence_score=0.8,
            source_document_id="doc1",
        )
        result = writer.create_relationship(rel, "Person", "Organization")
        assert result is True


class TestGraphReader:
    def test_search_entities_empty(self, reader):
        results = reader.search_entities("nonexistent")
        assert results == []

    def test_search_entities(self, writer, reader):
        for name in ["Alpha Corp", "Beta Corp", "Gamma Ltd"]:
            writer.upsert_entity(ExtractedEntity(
                name=name, entity_type="Organization", confidence=0.9
            ))

        results = reader.search_entities("Corp")
        assert len(results) == 2

    def test_search_with_type_filter(self, writer, reader):
        writer.upsert_entity(ExtractedEntity(
            name="Delta", entity_type="Person", confidence=0.9
        ))
        writer.upsert_entity(ExtractedEntity(
            name="Delta", entity_type="Organization", confidence=0.9
        ))

        results = reader.search_entities("Delta", "Person")
        assert len(results) == 1
        assert results[0]["entity_type"] == "Person"

    def test_get_entity(self, writer, reader):
        entity = ExtractedEntity(
            name="Test Location", entity_type="Location", confidence=0.9
        )
        writer.upsert_entity(entity)

        result = reader.get_entity(entity.id, "Location")
        assert result is not None

    def test_get_entity_not_found(self, reader):
        result = reader.get_entity("nonexistent", "Person")
        assert result is None

    def test_get_relationships(self, writer, reader):
        person = ExtractedEntity(
            name="Eve", entity_type="Person", confidence=0.9
        )
        org = ExtractedEntity(
            name="SecureCo", entity_type="Organization", confidence=0.85
        )
        writer.upsert_entity(person)
        writer.upsert_entity(org)

        rel = ExtractedRelationship(
            source_entity_id=person.id,
            target_entity_id=org.id,
            relationship_type=RelationshipType.MEMBER_OF,
            confidence_score=0.8,
            source_document_id="doc1",
        )
        writer.create_relationship(rel, "Person", "Organization")

        result = reader.get_relationships(person.id, "Person", depth=1)
        assert len(result["nodes"]) >= 1  # At least the root node
        assert len(result["edges"]) >= 1
