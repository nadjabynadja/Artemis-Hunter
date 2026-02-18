"""Generic Kafka producer for publishing messages."""

import json
import logging
from typing import Any

from confluent_kafka import Producer

from backend.config import settings

logger = logging.getLogger(__name__)


class KafkaProducer:
    """Generic Kafka producer that serializes messages as JSON."""

    def __init__(self, bootstrap_servers: str | None = None) -> None:
        self._producer = Producer({
            "bootstrap.servers": bootstrap_servers or settings.kafka_bootstrap_servers,
            "client.id": "artemis-hunter",
        })

    def produce(self, topic: str, value: dict[str, Any],
                key: str | None = None) -> None:
        """Produce a message to a Kafka topic.

        Args:
            topic: Target topic name.
            value: Message payload (will be JSON-serialized).
            key: Optional message key.
        """
        serialized = json.dumps(value, default=str).encode("utf-8")
        key_bytes = key.encode("utf-8") if key else None
        self._producer.produce(
            topic=topic,
            value=serialized,
            key=key_bytes,
            callback=self._delivery_report,
        )
        self._producer.poll(0)

    def flush(self, timeout: float = 10.0) -> int:
        """Flush pending messages."""
        return self._producer.flush(timeout)

    @staticmethod
    def _delivery_report(err, msg) -> None:
        if err:
            logger.error("Message delivery failed: %s", err)
        else:
            logger.debug("Message delivered to %s [%d]",
                         msg.topic(), msg.partition())
