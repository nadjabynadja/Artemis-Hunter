"""Tests for the extraction pipeline."""

from backend.ontology.schema import ExtractedEntity, RelationshipType
from backend.extraction.relationships import RelationshipExtractor


class TestRelationshipExtractor:
    def test_co_occurrence_extraction(self):
        extractor = RelationshipExtractor(co_occurrence_window=200)
        text = "John Smith met with Acme Corporation in Washington DC yesterday."
        entities = [
            ExtractedEntity(
                id="e1", name="John Smith", entity_type="Person",
                confidence=0.9, source_document_id="doc1"
            ),
            ExtractedEntity(
                id="e2", name="Acme Corporation", entity_type="Organization",
                confidence=0.85, source_document_id="doc1"
            ),
            ExtractedEntity(
                id="e3", name="Washington DC", entity_type="Location",
                confidence=0.9, source_document_id="doc1"
            ),
        ]

        relationships = extractor.extract(text, entities, "doc1")

        # Should find relationships between co-occurring entities
        assert len(relationships) > 0

        # Check relationship types
        rel_types = {r.relationship_type for r in relationships
                     if r.relationship_type != RelationshipType.MENTIONED_IN}
        # Person + Org should yield AFFILIATED_WITH
        assert RelationshipType.AFFILIATED_WITH in rel_types or \
               RelationshipType.ASSOCIATED_WITH in rel_types

    def test_mentioned_in_relationships(self):
        extractor = RelationshipExtractor()
        text = "The report mentions Alpha Inc."
        entities = [
            ExtractedEntity(
                id="e1", name="Alpha Inc", entity_type="Organization",
                confidence=0.9, source_document_id="doc1"
            ),
        ]

        relationships = extractor.extract(text, entities, "doc1")

        mentioned_in = [r for r in relationships
                        if r.relationship_type == RelationshipType.MENTIONED_IN]
        assert len(mentioned_in) == 1

    def test_empty_input(self):
        extractor = RelationshipExtractor()
        relationships = extractor.extract("", [], "doc1")
        assert relationships == []

    def test_single_entity_no_co_occurrence(self):
        extractor = RelationshipExtractor()
        text = "Only one entity here: Bob."
        entities = [
            ExtractedEntity(
                id="e1", name="Bob", entity_type="Person",
                confidence=0.9, source_document_id="doc1"
            ),
        ]

        relationships = extractor.extract(text, entities, "doc1")
        # Should only have MENTIONED_IN
        non_mentioned = [r for r in relationships
                         if r.relationship_type != RelationshipType.MENTIONED_IN]
        assert len(non_mentioned) == 0
