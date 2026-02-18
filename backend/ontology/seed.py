"""Initialize Kuzu with the base ontology schema."""

import logging

from backend.graph.client import KuzuClient
from backend.config import settings

logger = logging.getLogger(__name__)


def seed_database(db_path: str | None = None) -> KuzuClient:
    """Create a KuzuClient and initialize the schema.

    Args:
        db_path: Path to the Kuzu database directory. Defaults to settings value.

    Returns:
        The initialized KuzuClient.
    """
    path = db_path or settings.kuzu_db_path
    client = KuzuClient(path)
    client.initialize_schema()
    logger.info("Kuzu database seeded at %s", path)
    return client


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_database()
