"""Consumer for entities.extracted — publishes graph update commands."""

import json
import logging

from confluent_kafka import Consumer, KafkaError

from backend.config import settings
from backend.kafka.producer import KafkaProducer
from backend.kafka.topics import TOPIC_ENTITIES_EXTRACTED, TOPIC_GRAPH_UPDATES

logger = logging.getLogger(__name__)


class EntityExtractionConsumer:
    """Consumes extracted entities and queues graph write operations."""

    def __init__(self) -> None:
        self.consumer = Consumer({
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": "entity-extraction-consumer",
            "auto.offset.reset": "earliest",
        })
        self.producer = KafkaProducer()

    def start(self) -> None:
        """Subscribe and begin consuming extraction results."""
        self.consumer.subscribe([TOPIC_ENTITIES_EXTRACTED])
        logger.info("EntityExtractionConsumer started")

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
        """Forward extraction results as graph update commands."""
        try:
            payload = json.loads(msg.value().decode("utf-8"))

            # Publish as graph update
            self.producer.produce(
                TOPIC_GRAPH_UPDATES,
                value={
                    "action": "upsert_entities",
                    "document_id": payload.get("document_id", ""),
                    "entities": payload.get("entities", []),
                    "relationships": payload.get("relationships", []),
                },
                key=payload.get("document_id"),
            )
            self.producer.flush()
        except Exception as e:
            logger.error("Failed to process extraction result: %s", e, exc_info=True)
