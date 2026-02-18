"""OpenSanctions feed ingester for sanctions and PEP data."""

import logging
from uuid import uuid4

import httpx

from backend.ingest.base import BaseIngester, IngestResult
from backend.kafka.producer import KafkaProducer
from backend.kafka.topics import TOPIC_RAW_FEEDS

logger = logging.getLogger(__name__)

OPENSANCTIONS_API = "https://api.opensanctions.org"


class OpenSanctionsIngester(BaseIngester):
    """Fetches entity data from the OpenSanctions API."""

    def __init__(self, producer: KafkaProducer | None = None) -> None:
        super().__init__(producer)

    async def ingest(self, source: str, **kwargs) -> IngestResult:
        """Search OpenSanctions for matching entities.

        Args:
            source: Entity name to search for.
            **kwargs:
                schema: OpenSanctions schema filter (e.g., 'Person', 'Company').
                limit: Max results. Default 20.

        Returns:
            IngestResult with sanctions entity data.
        """
        schema = kwargs.get("schema")
        limit = kwargs.get("limit", 20)

        try:
            params: dict = {"q": source, "limit": str(limit)}
            if schema:
                params["schema"] = schema

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{OPENSANCTIONS_API}/search/default",
                    params=params,
                )
                response.raise_for_status()
                data = response.json()

            results = data.get("results", [])
            combined_text = []
            for entity in results:
                name = entity.get("caption", "")
                schema_type = entity.get("schema", "")
                properties = entity.get("properties", {})
                datasets = entity.get("datasets", [])

                text_parts = [
                    f"Name: {name}",
                    f"Type: {schema_type}",
                    f"Datasets: {', '.join(datasets)}",
                ]
                for prop_key, prop_vals in properties.items():
                    text_parts.append(f"{prop_key}: {', '.join(str(v) for v in prop_vals)}")

                entry_text = "\n".join(text_parts)
                combined_text.append(entry_text)

                # Publish each entity as a feed item
                feed_id = uuid4().hex
                feed_result = IngestResult(
                    document_id=feed_id,
                    source=f"opensanctions:{entity.get('id', '')}",
                    title=name,
                    text=entry_text,
                    metadata={
                        "feed": "opensanctions",
                        "schema": schema_type,
                        "datasets": datasets,
                    },
                )
                self.publish(TOPIC_RAW_FEEDS, feed_result)

            return IngestResult(
                document_id=uuid4().hex,
                source=f"opensanctions:{source}",
                title=f"OpenSanctions search: {source}",
                text="\n---\n".join(combined_text),
                metadata={
                    "feed": "opensanctions",
                    "result_count": len(results),
                    "query": source,
                },
            )

        except Exception as e:
            logger.error("OpenSanctions ingestion failed for '%s': %s", source, e)
            return IngestResult(
                document_id=uuid4().hex,
                source=f"opensanctions:{source}",
                success=False,
                error=str(e),
            )
