"""Graph write operations for Kuzu."""

import logging
from datetime import datetime

from backend.graph.client import KuzuClient
from backend.ontology.schema import (
    ExtractedEntity,
    ExtractedRelationship,
    ENTITY_TYPE_TO_MODEL,
    RELATIONSHIP_TABLE_MAP,
)

logger = logging.getLogger(__name__)


class GraphWriter:
    """Writes entities and relationships to the Kuzu graph."""

    def __init__(self, client: KuzuClient) -> None:
        self.client = client

    def upsert_entity(self, entity: ExtractedEntity) -> str:
        """Insert or update an entity node, deduplicating by name+type.

        Returns the entity ID (existing or new).
        """
        entity_type = entity.entity_type
        if entity_type not in ENTITY_TYPE_TO_MODEL:
            logger.warning("Unknown entity type: %s", entity_type)
            return entity.id

        # Check for existing entity with same name and type
        existing = self._find_entity_by_name(entity.name, entity_type)
        if existing:
            logger.debug("Dedup: entity '%s' (%s) already exists as %s",
                         entity.name, entity_type, existing)
            return existing

        # Build insert based on entity type
        now = datetime.utcnow().isoformat()
        if entity_type == "Person":
            self.client.execute(
                f"CREATE (p:Person {{id: $id, name: $name, aliases: $aliases, "
                f"nationality: '', date_of_birth: null, notes: '', "
                f"sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
                f"updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name,
                 "aliases": [], "now": now},
            )
        elif entity_type == "Organization":
            self.client.execute(
                f"CREATE (o:Organization {{id: $id, name: $name, aliases: $aliases, "
                f"org_type: '', country: '', founding_date: null, notes: '', "
                f"sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
                f"updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name,
                 "aliases": [], "now": now},
            )
        elif entity_type == "Location":
            self.client.execute(
                f"CREATE (l:Location {{id: $id, name: $name, coordinates: '', "
                f"location_type: '', country: '', notes: '', "
                f"sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
                f"updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name, "now": now},
            )
        elif entity_type == "Event":
            self.client.execute(
                f"CREATE (e:Event {{id: $id, name: $name, event_type: '', "
                f"date: null, description: '', notes: '', "
                f"sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
                f"updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name, "now": now},
            )
        elif entity_type == "Document":
            self.client.execute(
                f"CREATE (d:Document {{id: $id, title: $name, source_url: '', "
                f"ingested_at: timestamp($now), raw_text: '', summary: '', "
                f"sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
                f"updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name, "now": now},
            )
        elif entity_type == "Infrastructure":
            self.client.execute(
                f"CREATE (i:Infrastructure {{id: $id, name: $name, infra_type: '', "
                f"ip_address: '', domain: '', notes: '', "
                f"sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
                f"updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name, "now": now},
            )
        elif entity_type == "Financial":
            self.client.execute(
                f"CREATE (f:Financial {{id: $id, entity_name: $name, "
                f"account_type: '', amount: 0.0, currency: '', date: null, "
                f"notes: '', sensitivity_tag: 'UNCLASSIFIED', "
                f"created_at: timestamp($now), updated_at: timestamp($now)}})",
                {"id": entity.id, "name": entity.name, "now": now},
            )

        logger.info("Created entity %s: %s (%s)", entity.id, entity.name, entity_type)
        return entity.id

    def create_relationship(self, rel: ExtractedRelationship,
                            source_type: str, target_type: str) -> bool:
        """Create a relationship between two entities.

        Args:
            rel: The extracted relationship data.
            source_type: Entity type of the source node.
            target_type: Entity type of the target node.

        Returns:
            True if created successfully.
        """
        key = (rel.relationship_type.value, source_type, target_type)
        table_name = RELATIONSHIP_TABLE_MAP.get(key)
        if not table_name:
            logger.warning("No table mapping for relationship %s (%s -> %s)",
                           rel.relationship_type, source_type, target_type)
            return False

        now = rel.extracted_at.isoformat()
        query = (
            f"MATCH (a:{source_type}), (b:{target_type}) "
            f"WHERE a.id = $src AND b.id = $tgt "
            f"CREATE (a)-[:{table_name} {{confidence_score: $conf, "
            f"source_document_id: $doc_id, extracted_at: timestamp($now)}}]->(b)"
        )
        self.client.execute(query, {
            "src": rel.source_entity_id,
            "tgt": rel.target_entity_id,
            "conf": rel.confidence_score,
            "doc_id": rel.source_document_id,
            "now": now,
        })
        logger.info("Created relationship %s: %s -> %s",
                     rel.relationship_type, rel.source_entity_id, rel.target_entity_id)
        return True

    def write_document(self, doc_id: str, title: str, source_url: str,
                       raw_text: str, summary: str = "") -> None:
        """Write a document node to the graph."""
        now = datetime.utcnow().isoformat()
        self.client.execute(
            "CREATE (d:Document {id: $id, title: $title, source_url: $url, "
            "ingested_at: timestamp($now), raw_text: $text, summary: $summary, "
            "sensitivity_tag: 'UNCLASSIFIED', created_at: timestamp($now), "
            "updated_at: timestamp($now)})",
            {"id": doc_id, "title": title, "url": source_url,
             "text": raw_text, "summary": summary, "now": now},
        )

    def _find_entity_by_name(self, name: str, entity_type: str) -> str | None:
        """Find an entity by name and type. Returns its ID or None."""
        if entity_type == "Financial":
            name_field = "entity_name"
        elif entity_type == "Document":
            name_field = "title"
        else:
            name_field = "name"

        result = self.client.execute(
            f"MATCH (e:{entity_type}) WHERE e.{name_field} = $name RETURN e.id",
            {"name": name},
        )
        if result.has_next():
            row = result.get_next()
            return row[0]
        return None
