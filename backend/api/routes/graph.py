"""Graph API routes for entity and relationship queries."""

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import BaseModel

from backend.graph.reader import GraphReader

logger = logging.getLogger(__name__)
router = APIRouter()


class EntityResponse(BaseModel):
    """Response containing entity data and relationships."""
    entity: dict[str, Any]
    relationships: dict[str, Any] | None = None


class SearchResult(BaseModel):
    """Search result item."""
    id: str
    name: str
    entity_type: str


class SearchResponse(BaseModel):
    """Response from entity search."""
    results: list[SearchResult]
    count: int


class PathResponse(BaseModel):
    """Response from path finding."""
    nodes: list[Any]
    rels: list[Any]


def _get_reader(request: Request) -> GraphReader:
    """Get a GraphReader from the app state."""
    kuzu = request.app.state.kuzu
    return GraphReader(kuzu)


@router.get("/entity/{entity_type}/{entity_id}", response_model=EntityResponse)
async def get_entity(request: Request, entity_type: str, entity_id: str,
                     depth: int = Query(default=1, ge=0, le=5)):
    """Get an entity node and its immediate relationships.

    Args:
        entity_type: The entity type (Person, Organization, etc.).
        entity_id: The entity ID.
        depth: Relationship traversal depth (default 1, max 5).
    """
    reader = _get_reader(request)

    entity = reader.get_entity(entity_id, entity_type)
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    relationships = reader.get_relationships(entity_id, entity_type, depth)

    return EntityResponse(entity=entity, relationships=relationships)


@router.get("/search", response_model=SearchResponse)
async def search_entities(
    request: Request,
    q: str = Query(..., min_length=1),
    entity_type: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
):
    """Search entities by name substring.

    Args:
        q: Search query string.
        entity_type: Optional filter by entity type.
        limit: Maximum results (default 20, max 100).
    """
    reader = _get_reader(request)
    results = reader.search_entities(q, entity_type, limit)

    return SearchResponse(
        results=[SearchResult(**r) for r in results],
        count=len(results),
    )


@router.get("/path", response_model=PathResponse)
async def find_path(
    request: Request,
    entity_a_id: str = Query(...),
    entity_a_type: str = Query(...),
    entity_b_id: str = Query(...),
    entity_b_type: str = Query(...),
    max_depth: int = Query(default=5, ge=1, le=10),
):
    """Find shortest path between two entities.

    Args:
        entity_a_id: Starting entity ID.
        entity_a_type: Starting entity type.
        entity_b_id: Target entity ID.
        entity_b_type: Target entity type.
        max_depth: Maximum traversal depth (default 5, max 10).
    """
    reader = _get_reader(request)
    path = reader.find_path(
        entity_a_id, entity_a_type,
        entity_b_id, entity_b_type,
        max_depth,
    )
    return PathResponse(**path)
