"""GDELT feed ingester for global event monitoring."""

import logging
from uuid import uuid4

import httpx

from backend.ingest.base import BaseIngester, IngestResult
from backend.kafka.producer import KafkaProducer
from backend.kafka.topics import TOPIC_RAW_FEEDS

logger = logging.getLogger(__name__)

GDELT_GKG_API = "https://api.gdeltproject.org/api/v2/doc/doc"


class GDELTIngester(BaseIngester):
    """Fetches articles and events from the GDELT Project API."""

    def __init__(self, producer: KafkaProducer | None = None) -> None:
        super().__init__(producer)

    async def ingest(self, source: str, **kwargs) -> IngestResult:
        """Query GDELT for articles matching a search term.

        Args:
            source: Search query string.
            **kwargs:
                mode: GDELT mode (artlist, artgallery, etc.). Default artlist.
                max_records: Maximum records to fetch. Default 25.
                timespan: Timespan string (e.g., '24h', '7d'). Default '24h'.

        Returns:
            IngestResult with concatenated article texts.
        """
        mode = kwargs.get("mode", "artlist")
        max_records = kwargs.get("max_records", 25)
        timespan = kwargs.get("timespan", "24h")

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    GDELT_GKG_API,
                    params={
                        "query": source,
                        "mode": mode,
                        "maxrecords": str(max_records),
                        "timespan": timespan,
                        "format": "json",
                    },
                )
                response.raise_for_status()
                data = response.json()

            articles = data.get("articles", [])
            combined_text = []
            for article in articles:
                title = article.get("title", "")
                url = article.get("url", "")
                combined_text.append(f"Title: {title}\nURL: {url}\n")

                # Publish each article as a separate feed item
                feed_id = uuid4().hex
                feed_result = IngestResult(
                    document_id=feed_id,
                    source=url,
                    title=title,
                    text=f"{title}",
                    metadata={"feed": "gdelt", "query": source},
                )
                self.publish(TOPIC_RAW_FEEDS, feed_result)

            summary_text = "\n".join(combined_text)
            return IngestResult(
                document_id=uuid4().hex,
                source=f"gdelt:{source}",
                title=f"GDELT query: {source}",
                text=summary_text,
                metadata={
                    "feed": "gdelt",
                    "article_count": len(articles),
                    "query": source,
                },
            )

        except Exception as e:
            logger.error("GDELT ingestion failed for '%s': %s", source, e)
            return IngestResult(
                document_id=uuid4().hex,
                source=f"gdelt:{source}",
                success=False,
                error=str(e),
            )
