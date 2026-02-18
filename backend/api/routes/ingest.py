"""Ingest API routes for document and URL ingestion."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from pydantic import BaseModel

from backend.ingest.document import DocumentIngester
from backend.ingest.scraper import PlaywrightScraper

logger = logging.getLogger(__name__)
router = APIRouter()


class IngestDocumentRequest(BaseModel):
    """Request body for document ingestion."""
    url: Optional[str] = None
    text: Optional[str] = None
    title: str = ""
    analyst_id: str = ""


class ScrapeRequest(BaseModel):
    """Request body for web scraping."""
    url: str
    wait_for: Optional[str] = None
    timeout: int = 30000
    analyst_id: str = ""


class IngestResponse(BaseModel):
    """Response from an ingestion operation."""
    document_id: str
    source: str
    title: str
    success: bool
    error: str = ""


@router.post("/document", response_model=IngestResponse)
async def ingest_document(request: Request, body: IngestDocumentRequest):
    """Upload a file or URL for ingestion.

    Accepts either a URL to fetch or raw text content.
    The document is published to the raw.documents Kafka topic
    for extraction processing.
    """
    ingester = DocumentIngester()
    audit = request.app.state.audit

    if body.url:
        result = await ingester.ingest(body.url)
    elif body.text:
        result = await ingester.ingest_raw_text(
            text=body.text, title=body.title
        )
    else:
        raise HTTPException(
            status_code=400,
            detail="Either 'url' or 'text' must be provided",
        )

    # Log to audit
    audit.log_ingest(
        document_id=result.document_id,
        source=result.source,
        title=result.title,
        status="success" if result.success else "error",
        error=result.error,
    )

    return IngestResponse(
        document_id=result.document_id,
        source=result.source,
        title=result.title,
        success=result.success,
        error=result.error,
    )


@router.post("/document/upload", response_model=IngestResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    analyst_id: str = Form(""),
):
    """Upload a file directly for ingestion."""
    ingester = DocumentIngester()
    audit = request.app.state.audit

    content = await file.read()
    text = content.decode("utf-8", errors="replace")

    result = await ingester.ingest_raw_text(
        text=text, title=file.filename or "Uploaded File"
    )

    audit.log_ingest(
        document_id=result.document_id,
        source="file_upload",
        title=result.title,
        status="success" if result.success else "error",
        error=result.error,
    )

    return IngestResponse(
        document_id=result.document_id,
        source=result.source,
        title=result.title,
        success=result.success,
        error=result.error,
    )


@router.post("/scrape", response_model=IngestResponse)
async def scrape_url(request: Request, body: ScrapeRequest):
    """Trigger a Playwright scraper on a URL.

    Renders JavaScript and extracts the page text content.
    """
    scraper = PlaywrightScraper()
    audit = request.app.state.audit

    result = await scraper.ingest(
        body.url,
        wait_for=body.wait_for,
        timeout=body.timeout,
    )

    audit.log_ingest(
        document_id=result.document_id,
        source=result.source,
        title=result.title,
        status="success" if result.success else "error",
        error=result.error,
    )

    return IngestResponse(
        document_id=result.document_id,
        source=result.source,
        title=result.title,
        success=result.success,
        error=result.error,
    )
