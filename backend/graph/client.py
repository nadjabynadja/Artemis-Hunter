"""Kuzu connection and query client."""

import logging
from pathlib import Path

import kuzu

from backend.ontology.schema import KUZU_NODE_TABLES, KUZU_REL_TABLES

logger = logging.getLogger(__name__)


class KuzuClient:
    """Manages connections to the Kuzu embedded graph database."""

    def __init__(self, db_path: str) -> None:
        # Ensure parent directory exists; Kuzu creates the db directory itself
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db = kuzu.Database(db_path)
        self.conn = kuzu.Connection(self.db)
        logger.info("Kuzu database opened at %s", db_path)

    def initialize_schema(self) -> None:
        """Create all node and relationship tables."""
        for ddl in KUZU_NODE_TABLES:
            try:
                self.conn.execute(ddl)
            except Exception as e:
                logger.debug("Schema DDL skipped (may already exist): %s", e)

        for ddl in KUZU_REL_TABLES:
            try:
                self.conn.execute(ddl)
            except Exception as e:
                logger.debug("Schema DDL skipped (may already exist): %s", e)

        logger.info("Kuzu schema initialized")

    def execute(self, query: str, parameters: dict | None = None) -> kuzu.QueryResult:
        """Execute a Cypher query and return the result."""
        if parameters:
            return self.conn.execute(query, parameters)
        return self.conn.execute(query)

    def close(self) -> None:
        """Close the database connection."""
        # Kuzu Python bindings handle cleanup via __del__
        logger.info("Kuzu connection closed")
