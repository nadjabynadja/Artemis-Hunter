"""Audit API routes for retrieving query and ingestion logs."""

import logging
from typing import Any, Optional

from fastapi import APIRouter, Request, Query

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/queries")
async def get_query_log(
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
    analyst_id: Optional[str] = Query(default=None),
) -> list[dict[str, Any]]:
    """Retrieve query audit log entries.

    Args:
        limit: Maximum number of entries to return.
        analyst_id: Optional filter by analyst ID.

    Returns:
        List of query log entries ordered by timestamp descending.
    """
    audit = request.app.state.audit
    return audit.get_query_log(limit=limit, analyst_id=analyst_id)


@router.get("/ingest")
async def get_ingest_log(
    request: Request,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[dict[str, Any]]:
    """Retrieve ingestion audit log entries.

    Args:
        limit: Maximum number of entries to return.

    Returns:
        List of ingest log entries ordered by timestamp descending.
    """
    audit = request.app.state.audit
    return audit.get_ingest_log(limit=limit)
