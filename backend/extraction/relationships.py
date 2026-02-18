"""Relationship extraction logic from text and entity co-occurrence."""

import logging
from datetime import datetime
from itertools import combinations

from backend.ontology.schema import (
    ExtractedEntity,
    ExtractedRelationship,
    RelationshipType,
    RELATIONSHIP_TABLE_MAP,
)

logger = logging.getLogger(__name__)

# Heuristic relationship inference based on entity type pairs
TYPE_PAIR_RELATIONSHIPS: dict[tuple[str, str], RelationshipType] = {
    ("Person", "Organization"): RelationshipType.AFFILIATED_WITH,
    ("Person", "Location"): RelationshipType.LOCATED_AT,
    ("Person", "Event"): RelationshipType.PARTICIPATED_IN,
    ("Organization", "Location"): RelationshipType.LOCATED_AT,
    ("Organization", "Event"): RelationshipType.PARTICIPATED_IN,
    ("Event", "Location"): RelationshipType.OCCURRED_AT,
    ("Person", "Infrastructure"): RelationshipType.CONTROLS,
    ("Person", "Financial"): RelationshipType.CONTROLS,
    ("Organization", "Infrastructure"): RelationshipType.CONTROLS,
    ("Organization", "Financial"): RelationshipType.CONTROLS,
    ("Infrastructure", "Infrastructure"): RelationshipType.CONNECTED_TO,
}


class RelationshipExtractor:
    """Extracts relationships between entities using co-occurrence heuristics.

    Entities that appear in the same text passage are assumed to have a
    relationship. The relationship type is inferred from the entity type pair.
    """

    def __init__(self, co_occurrence_window: int = 200) -> None:
        self.co_occurrence_window = co_occurrence_window

    def extract(self, text: str, entities: list[ExtractedEntity],
                source_document_id: str = "") -> list[ExtractedRelationship]:
        """Extract relationships based on entity co-occurrence in text.

        Entities that appear within `co_occurrence_window` characters of each
        other are considered potentially related.

        Args:
            text: The source text.
            entities: Pre-extracted entities with source positions.
            source_document_id: Provenance document ID.

        Returns:
            List of extracted relationships.
        """
        relationships: list[ExtractedRelationship] = []

        # Find entity positions in text
        entity_positions: list[tuple[ExtractedEntity, int]] = []
        for entity in entities:
            pos = text.lower().find(entity.name.lower())
            if pos >= 0:
                entity_positions.append((entity, pos))

        # Sort by position
        entity_positions.sort(key=lambda x: x[1])

        # Check co-occurrence within window
        for i, (entity_a, pos_a) in enumerate(entity_positions):
            for entity_b, pos_b in entity_positions[i + 1:]:
                if pos_b - pos_a > self.co_occurrence_window:
                    break

                if entity_a.entity_type == entity_b.entity_type == entity_a.name:
                    continue  # Skip self-referential

                rel = self._infer_relationship(
                    entity_a, entity_b, source_document_id
                )
                if rel:
                    relationships.append(rel)

        # Also create MENTIONED_IN relationships for all entities
        for entity in entities:
            if entity.source_document_id:
                relationships.append(ExtractedRelationship(
                    source_entity_id=entity.id,
                    target_entity_id=entity.source_document_id,
                    relationship_type=RelationshipType.MENTIONED_IN,
                    confidence_score=0.9,
                    source_document_id=source_document_id,
                    extracted_at=datetime.utcnow(),
                ))

        logger.info("Extracted %d relationships from %d entities",
                     len(relationships), len(entities))
        return relationships

    def _infer_relationship(
        self, entity_a: ExtractedEntity, entity_b: ExtractedEntity,
        source_document_id: str,
    ) -> ExtractedRelationship | None:
        """Infer a relationship type from an entity pair."""
        type_pair = (entity_a.entity_type, entity_b.entity_type)
        rel_type = TYPE_PAIR_RELATIONSHIPS.get(type_pair)

        if not rel_type:
            # Try reversed pair
            reversed_pair = (entity_b.entity_type, entity_a.entity_type)
            rel_type = TYPE_PAIR_RELATIONSHIPS.get(reversed_pair)
            if rel_type:
                # Swap so source matches expected direction
                entity_a, entity_b = entity_b, entity_a
            else:
                # Fall back to ASSOCIATED_WITH
                rel_type = RelationshipType.ASSOCIATED_WITH

        # Check if this relationship has a valid table mapping
        key = (rel_type.value, entity_a.entity_type, entity_b.entity_type)
        if key not in RELATIONSHIP_TABLE_MAP:
            return None

        confidence = min(entity_a.confidence, entity_b.confidence) * 0.8

        return ExtractedRelationship(
            source_entity_id=entity_a.id,
            target_entity_id=entity_b.id,
            relationship_type=rel_type,
            confidence_score=confidence,
            source_document_id=source_document_id,
            extracted_at=datetime.utcnow(),
        )
