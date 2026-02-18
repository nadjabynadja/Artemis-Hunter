"""Graph traversal tools exposed to the Claude reasoning agent."""

import json
import logging
from typing import Any

from backend.graph.client import KuzuClient
from backend.graph.reader import GraphReader
from backend.config import settings

logger = logging.getLogger(__name__)


class GraphTools:
    """Tools for the LangGraph agent to query the knowledge graph."""

    def __init__(self, kuzu_client: KuzuClient | None = None) -> None:
        client = kuzu_client or KuzuClient(settings.kuzu_db_path)
        self.reader = GraphReader(client)

    def search_entities(self, query: str,
                        entity_type: str | None = None) -> str:
        """Search for entities in the knowledge graph.

        Args:
            query: Search string to match against entity names.
            entity_type: Optional filter by entity type.

        Returns:
            JSON string of matching entities.
        """
        results = self.reader.search_entities(query, entity_type)
        return json.dumps(results, default=str)

    def get_relationships(self, entity_id: str, entity_type: str,
                          depth: int = 1) -> str:
        """Get relationships for an entity up to a given depth.

        Args:
            entity_id: The entity node ID.
            entity_type: The entity type (Person, Organization, etc.).
            depth: How many hops to traverse (default 1).

        Returns:
            JSON string with nodes and edges.
        """
        results = self.reader.get_relationships(entity_id, entity_type, depth)
        return json.dumps(results, default=str)

    def get_document(self, document_id: str) -> str:
        """Retrieve a source document by ID.

        Args:
            document_id: The document ID.

        Returns:
            JSON string of the document data.
        """
        doc = self.reader.get_document(document_id)
        if doc:
            return json.dumps(doc, default=str)
        return json.dumps({"error": "Document not found"})

    def find_path(self, entity_a_id: str, entity_a_type: str,
                  entity_b_id: str, entity_b_type: str) -> str:
        """Find the shortest path between two entities.

        Args:
            entity_a_id: Source entity ID.
            entity_a_type: Source entity type.
            entity_b_id: Target entity ID.
            entity_b_type: Target entity type.

        Returns:
            JSON string with path nodes and relationships.
        """
        path = self.reader.find_path(
            entity_a_id, entity_a_type,
            entity_b_id, entity_b_type,
        )
        return json.dumps(path, default=str)

    def summarize_subgraph(self, entity_ids: list[str]) -> str:
        """Get a subgraph for summarization by Claude.

        Args:
            entity_ids: List of entity IDs to include.

        Returns:
            JSON string with subgraph data.
        """
        subgraph = self.reader.get_subgraph(entity_ids)
        return json.dumps(subgraph, default=str)


# Tool definitions for LangGraph / Anthropic tool use
TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_entities",
        "description": (
            "Search for entities in the knowledge graph by name. "
            "Optionally filter by entity type."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search string to match against entity names.",
                },
                "entity_type": {
                    "type": "string",
                    "description": "Optional entity type filter (Person, Organization, Location, Event, Document, Infrastructure, Financial).",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_relationships",
        "description": (
            "Get the relationships and connected entities for a given entity, "
            "traversing up to 'depth' hops in the graph."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "entity_id": {
                    "type": "string",
                    "description": "The ID of the entity to start from.",
                },
                "entity_type": {
                    "type": "string",
                    "description": "The type of the entity (Person, Organization, etc.).",
                },
                "depth": {
                    "type": "integer",
                    "description": "Number of hops to traverse. Default 1.",
                    "default": 1,
                },
            },
            "required": ["entity_id", "entity_type"],
        },
    },
    {
        "name": "get_document",
        "description": "Retrieve a source document's full text and metadata by its ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "document_id": {
                    "type": "string",
                    "description": "The ID of the document to retrieve.",
                },
            },
            "required": ["document_id"],
        },
    },
    {
        "name": "find_path",
        "description": (
            "Find the shortest path between two entities in the knowledge graph."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "entity_a_id": {
                    "type": "string",
                    "description": "The ID of the starting entity.",
                },
                "entity_a_type": {
                    "type": "string",
                    "description": "The type of the starting entity.",
                },
                "entity_b_id": {
                    "type": "string",
                    "description": "The ID of the target entity.",
                },
                "entity_b_type": {
                    "type": "string",
                    "description": "The type of the target entity.",
                },
            },
            "required": ["entity_a_id", "entity_a_type", "entity_b_id", "entity_b_type"],
        },
    },
    {
        "name": "summarize_subgraph",
        "description": (
            "Get a subgraph containing the specified entities and their "
            "interconnections, suitable for summarization."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "entity_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of entity IDs to include in the subgraph.",
                },
            },
            "required": ["entity_ids"],
        },
    },
]
