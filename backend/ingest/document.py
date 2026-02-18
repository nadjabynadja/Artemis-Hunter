"""PDF, text, and HTML document ingestion."""

import logging
from pathlib import Path
from uuid import uuid4

import httpx

from backend.ingest.base import BaseIngester, IngestResult
from backend.kafka.topics import TOPIC_RAW_DOCUMENTS

logger = logging.getLogger(__name__)


class DocumentIngester(BaseIngester):
    """Ingests PDF, text, and HTML documents."""

    async def ingest(self, source: str, **kwargs) -> IngestResult:
        """Ingest a document from a file path or URL.

        Args:
            source: File path or HTTP(S) URL.

        Returns:
            IngestResult with extracted text.
        """
        doc_id = uuid4().hex

        try:
            if source.startswith(("http://", "https://")):
                text, title = await self._fetch_url(source)
            else:
                text, title = self._read_file(source)

            result = IngestResult(
                document_id=doc_id,
                source=source,
                title=title or source,
                text=text,
            )
            self.publish(TOPIC_RAW_DOCUMENTS, result)
            return result

        except Exception as e:
            logger.error("Document ingestion failed for %s: %s", source, e)
            return IngestResult(
                document_id=doc_id,
                source=source,
                success=False,
                error=str(e),
            )

    async def ingest_raw_text(self, text: str, title: str = "",
                              source: str = "direct_upload") -> IngestResult:
        """Ingest raw text directly.

        Args:
            text: The document text.
            title: Document title.
            source: Source identifier.

        Returns:
            IngestResult.
        """
        doc_id = uuid4().hex
        result = IngestResult(
            document_id=doc_id,
            source=source,
            title=title or "Direct Upload",
            text=text,
        )
        self.publish(TOPIC_RAW_DOCUMENTS, result)
        return result

    async def _fetch_url(self, url: str) -> tuple[str, str]:
        """Fetch text content from a URL."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")

            if "text/html" in content_type:
                text = self._extract_text_from_html(response.text)
            else:
                text = response.text

            return text, url

    def _read_file(self, path: str) -> tuple[str, str]:
        """Read text content from a local file."""
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        suffix = file_path.suffix.lower()
        if suffix in (".txt", ".md", ".csv", ".json"):
            text = file_path.read_text(encoding="utf-8")
        elif suffix == ".html":
            raw = file_path.read_text(encoding="utf-8")
            text = self._extract_text_from_html(raw)
        else:
            # For unsupported formats, read as text
            text = file_path.read_text(encoding="utf-8", errors="replace")

        return text, file_path.name

    @staticmethod
    def _extract_text_from_html(html: str) -> str:
        """Basic HTML text extraction (strip tags)."""
        import re
        # Remove script and style blocks
        text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL)
        # Remove tags
        text = re.sub(r"<[^>]+>", " ", text)
        # Normalize whitespace
        text = re.sub(r"\s+", " ", text).strip()
        return text
