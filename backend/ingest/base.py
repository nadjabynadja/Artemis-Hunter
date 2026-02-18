"""Abstract base ingester for all data sources."""

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from uuid import uuid4

from pydantic import BaseModel, Field

from backend.kafka.producer import KafkaProducer

logger = logging.getLogger(__name__)


class IngestResult(BaseModel):
    """Result of an ingestion operation."""

    document_id: str = Field(default_factory=lambda: uuid4().hex)
    source: str
    title: str = ""
    text: str = ""
    ingested_at: datetime = Field(default_factory=datetime.utcnow)
    metadata: dict = Field(default_factory=dict)
    success: bool = True
    error: str = ""


class BaseIngester(ABC):
    """Abstract base class for data ingesters."""

    def __init__(self, producer: KafkaProducer | None = None) -> None:
        self.producer = producer or KafkaProducer()

    @abstractmethod
    async def ingest(self, source: str, **kwargs) -> IngestResult:
        """Ingest data from a source.

        Args:
            source: The data source (URL, file path, etc.)

        Returns:
            IngestResult with the ingestion outcome.
        """
        ...

    def publish(self, topic: str, result: IngestResult) -> None:
        """Publish an ingestion result to a Kafka topic."""
        self.producer.produce(
            topic=topic,
            value=result.model_dump(),
            key=result.document_id,
        )
        self.producer.flush()
        logger.info("Published %s to %s", result.document_id, topic)
