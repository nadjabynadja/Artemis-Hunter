"""Consumer for raw.documents topic — triggers entity extraction."""

import json
import logging

from confluent_kafka import Consumer, KafkaError

from backend.config import settings
from backend.extraction.ner import NERPipeline
from backend.extraction.relationships import RelationshipExtractor
from backend.kafka.producer import KafkaProducer
from backend.kafka.topics import TOPIC_RAW_DOCUMENTS, TOPIC_ENTITIES_EXTRACTED

logger = logging.getLogger(__name__)


class RawDocumentsConsumer:
    """Consumes raw documents and runs the extraction pipeline."""

    def __init__(self) -> None:
        self.consumer = Consumer({
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": "raw-documents-consumer",
            "auto.offset.reset": "earliest",
        })
        self.producer = KafkaProducer()
        self.ner_pipeline = NERPipeline()
        self.rel_extractor = RelationshipExtractor()

    def start(self) -> None:
        """Subscribe and begin consuming messages."""
        self.consumer.subscribe([TOPIC_RAW_DOCUMENTS])
        logger.info("RawDocumentsConsumer started")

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
        """Extract entities and relationships from a raw document."""
        try:
            payload = json.loads(msg.value().decode("utf-8"))
            document_id = payload.get("document_id", "")
            text = payload.get("text", "")

            if not text:
                return

            # Run NER extraction
            entities = self.ner_pipeline.extract(text, document_id)

            # Run relationship extraction
            relationships = self.rel_extractor.extract(text, entities, document_id)

            # Publish results
            result = {
                "document_id": document_id,
                "entities": [e.model_dump() for e in entities],
                "relationships": [r.model_dump() for r in relationships],
            }
            self.producer.produce(
                TOPIC_ENTITIES_EXTRACTED,
                value=result,
                key=document_id,
            )
            self.producer.flush()
            logger.info("Extracted %d entities and %d relationships from %s",
                        len(entities), len(relationships), document_id)
        except Exception as e:
            logger.error("Failed to process document: %s", e, exc_info=True)
