"""Consumer for graph.updates — writes entities and relationships to Kuzu."""

import json
import logging

from confluent_kafka import Consumer, KafkaError

from backend.config import settings
from backend.graph.client import KuzuClient
from backend.graph.writer import GraphWriter
from backend.kafka.topics import TOPIC_GRAPH_UPDATES
from backend.ontology.schema import ExtractedEntity, ExtractedRelationship

logger = logging.getLogger(__name__)


class GraphWriterConsumer:
    """Consumes graph update commands and writes to Kuzu."""

    def __init__(self, kuzu_client: KuzuClient | None = None) -> None:
        self.consumer = Consumer({
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": "graph-writer-consumer",
            "auto.offset.reset": "earliest",
        })
        client = kuzu_client or KuzuClient(settings.kuzu_db_path)
        self.writer = GraphWriter(client)

    def start(self) -> None:
        """Subscribe and begin consuming graph updates."""
        self.consumer.subscribe([TOPIC_GRAPH_UPDATES])
        logger.info("GraphWriterConsumer started")

        try:
            while True:
                msg = self.consumer.poll(timeout=1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    logger.error("Consumer error: %s", msg.error())
                    continue

                self._process_message(msg)
        except KeyboardInterrupt:
            pass
        finally:
            self.consumer.close()

    def _process_message(self, msg) -> None:
        """Write entities and relationships to Kuzu."""
        try:
            payload = json.loads(msg.value().decode("utf-8"))
            action = payload.get("action")

            if action == "upsert_entities":
                entity_id_map: dict[str, tuple[str, str]] = {}

                # Upsert entities
                for entity_data in payload.get("entities", []):
                    entity = ExtractedEntity(**entity_data)
                    actual_id = self.writer.upsert_entity(entity)
                    entity_id_map[entity.id] = (actual_id, entity.entity_type)

                # Create relationships
                for rel_data in payload.get("relationships", []):
                    rel = ExtractedRelationship(**rel_data)
                    src_info = entity_id_map.get(rel.source_entity_id)
                    tgt_info = entity_id_map.get(rel.target_entity_id)
                    if src_info and tgt_info:
                        rel.source_entity_id = src_info[0]
                        rel.target_entity_id = tgt_info[0]
                        self.writer.create_relationship(
                            rel, src_info[1], tgt_info[1]
                        )

                logger.info("Processed graph update for document %s",
                            payload.get("document_id", "unknown"))
        except Exception as e:
            logger.error("Failed to write graph update: %s", e, exc_info=True)
