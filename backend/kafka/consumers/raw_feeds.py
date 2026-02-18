"""Consumer for raw.feeds topic — processes streaming feed data."""

import json
import logging

from confluent_kafka import Consumer, KafkaError

from backend.config import settings
from backend.extraction.ner import NERPipeline
from backend.extraction.relationships import RelationshipExtractor
from backend.kafka.producer import KafkaProducer
from backend.kafka.topics import TOPIC_RAW_FEEDS, TOPIC_ENTITIES_EXTRACTED

logger = logging.getLogger(__name__)


class RawFeedsConsumer:
    """Consumes streaming feed data and runs extraction."""

    def __init__(self) -> None:
        self.consumer = Consumer({
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": "raw-feeds-consumer",
            "auto.offset.reset": "earliest",
        })
        self.producer = KafkaProducer()
        self.ner_pipeline = NERPipeline()
        self.rel_extractor = RelationshipExtractor()

    def start(self) -> None:
        """Subscribe and begin consuming feed messages."""
        self.consumer.subscribe([TOPIC_RAW_FEEDS])
        logger.info("RawFeedsConsumer started")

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
        """Process a feed message for entity extraction."""
        try:
            payload = json.loads(msg.value().decode("utf-8"))
            feed_id = payload.get("feed_id", "")
            text = payload.get("text", "")
            source = payload.get("source", "unknown")

            if not text:
                return

            entities = self.ner_pipeline.extract(text, feed_id)
            relationships = self.rel_extractor.extract(text, entities, feed_id)

            result = {
                "document_id": feed_id,
                "source": source,
                "entities": [e.model_dump() for e in entities],
                "relationships": [r.model_dump() for r in relationships],
            }
            self.producer.produce(
                TOPIC_ENTITIES_EXTRACTED,
                value=result,
                key=feed_id,
            )
            self.producer.flush()
            logger.info("Extracted %d entities from feed %s (%s)",
                        len(entities), feed_id, source)
        except Exception as e:
            logger.error("Failed to process feed message: %s", e, exc_info=True)
