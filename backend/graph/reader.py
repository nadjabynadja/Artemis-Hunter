"""Graph read and traversal operations for Kuzu."""

import logging
from typing import Any

from backend.graph.client import KuzuClient

logger = logging.getLogger(__name__)


class GraphReader:
    """Reads and traverses the Kuzu knowledge graph."""

    def __init__(self, client: KuzuClient) -> None:
        self.client = client

    def get_entity(self, entity_id: str, entity_type: str) -> dict[str, Any] | None:
        """Get a single entity by ID and type."""
        result = self.client.execute(
            f"MATCH (e:{entity_type}) WHERE e.id = $id RETURN e.*",
            {"id": entity_id},
        )
        if result.has_next():
            columns = result.get_column_names()
            row = result.get_next()
            return dict(zip(columns, row))
        return None

    def search_entities(self, query: str, entity_type: str | None = None,
                        limit: int = 20) -> list[dict[str, Any]]:
        """Search entities by name substring.

        Args:
            query: Search string to match against entity names.
            entity_type: Optional entity type to filter by.
            limit: Maximum number of results.

        Returns:
            List of matching entity dicts.
        """
        types_to_search = (
            [entity_type] if entity_type
            else ["Person", "Organization", "Location", "Event",
                  "Document", "Infrastructure", "Financial"]
        )
        results: list[dict[str, Any]] = []
        for etype in types_to_search:
            name_field = (
                "entity_name" if etype == "Financial"
                else "title" if etype == "Document"
                else "name"
            )
            try:
                res = self.client.execute(
                    f"MATCH (e:{etype}) WHERE e.{name_field} CONTAINS $q "
                    f"RETURN e.id, e.{name_field}, '{etype}' AS entity_type "
                    f"LIMIT $limit",
                    {"q": query, "limit": limit},
                )
                while res.has_next():
                    row = res.get_next()
                    results.append({
                        "id": row[0],
                        "name": row[1],
                        "entity_type": row[2],
                    })
            except Exception as e:
                logger.debug("Search on %s failed: %s", etype, e)

        return results[:limit]

    def get_relationships(self, entity_id: str, entity_type: str,
                          depth: int = 1) -> dict[str, Any]:
        """Get an entity and its relationships up to a given depth.

        Returns a dict with 'nodes' and 'edges' for graph visualization.
        """
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []
        visited_nodes: set[str] = set()

        # Get the root entity
        root = self.get_entity(entity_id, entity_type)
        if not root:
            return {"nodes": [], "edges": []}

        root["entity_type"] = entity_type
        nodes.append(root)
        visited_nodes.add(entity_id)

        # Traverse outgoing and incoming relationships
        self._traverse(entity_id, entity_type, depth, nodes, edges, visited_nodes)

        return {"nodes": nodes, "edges": edges}

    def find_path(self, entity_a_id: str, entity_a_type: str,
                  entity_b_id: str, entity_b_type: str,
                  max_depth: int = 5) -> list[dict[str, Any]]:
        """Find shortest path between two entities.

        Uses recursive Kuzu queries to find connections.
        Returns a list of nodes and edges in the path.
        """
        try:
            result = self.client.execute(
                f"MATCH path = (a:{entity_a_type})-[* ALL SHORTEST 1..{max_depth}]-(b:{entity_b_type}) "
                f"WHERE a.id = $a_id AND b.id = $b_id "
                f"RETURN nodes(path), rels(path) LIMIT 1",
                {"a_id": entity_a_id, "b_id": entity_b_id},
            )
            if result.has_next():
                row = result.get_next()
                return {"nodes": row[0], "rels": row[1]}
        except Exception as e:
            logger.warning("Path finding failed: %s", e)

        return {"nodes": [], "rels": []}

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        """Retrieve a full document by ID."""
        return self.get_entity(document_id, "Document")

    def get_subgraph(self, entity_ids: list[str]) -> dict[str, Any]:
        """Get a subgraph containing the specified entities and their interconnections."""
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        entity_types = ["Person", "Organization", "Location", "Event",
                        "Document", "Infrastructure", "Financial"]

        # Collect all requested nodes
        for eid in entity_ids:
            for etype in entity_types:
                entity = self.get_entity(eid, etype)
                if entity:
                    entity["entity_type"] = etype
                    nodes.append(entity)
                    break

        return {"nodes": nodes, "edges": edges}

    def _traverse(self, entity_id: str, entity_type: str, depth: int,
                  nodes: list, edges: list, visited: set) -> None:
        """Recursively traverse relationships from an entity."""
        if depth <= 0:
            return

        all_types = ["Person", "Organization", "Location", "Event",
                     "Document", "Infrastructure", "Financial"]

        # Check outgoing relationships across all relationship tables
        for target_type in all_types:
            try:
                result = self.client.execute(
                    f"MATCH (a:{entity_type})-[r]->(b:{target_type}) "
                    f"WHERE a.id = $id "
                    f"RETURN b.id, b.name, '{target_type}' AS type, "
                    f"label(r) AS rel_type",
                    {"id": entity_id},
                )
                while result.has_next():
                    row = result.get_next()
                    target_id = row[0]
                    edges.append({
                        "source": entity_id,
                        "target": target_id,
                        "relationship": row[3],
                    })
                    if target_id not in visited:
                        visited.add(target_id)
                        nodes.append({
                            "id": target_id,
                            "name": row[1],
                            "entity_type": row[2],
                        })
                        self._traverse(target_id, target_type, depth - 1,
                                       nodes, edges, visited)
            except Exception:
                continue

        # Check incoming relationships
        for source_type in all_types:
            try:
                result = self.client.execute(
                    f"MATCH (a:{source_type})-[r]->(b:{entity_type}) "
                    f"WHERE b.id = $id "
                    f"RETURN a.id, a.name, '{source_type}' AS type, "
                    f"label(r) AS rel_type",
                    {"id": entity_id},
                )
                while result.has_next():
                    row = result.get_next()
                    source_id = row[0]
                    edges.append({
                        "source": source_id,
                        "target": entity_id,
                        "relationship": row[3],
                    })
                    if source_id not in visited:
                        visited.add(source_id)
                        nodes.append({
                            "id": source_id,
                            "name": row[1],
                            "entity_type": row[2],
                        })
                        self._traverse(source_id, source_type, depth - 1,
                                       nodes, edges, visited)
            except Exception:
                continue
