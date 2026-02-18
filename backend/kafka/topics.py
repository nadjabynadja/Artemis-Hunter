"""Kafka topic definitions and admin client utilities."""

import logging

from confluent_kafka.admin import AdminClient, NewTopic

from backend.config import settings

logger = logging.getLogger(__name__)

# Topic definitions
TOPIC_RAW_DOCUMENTS = "raw.documents"
TOPIC_RAW_FEEDS = "raw.feeds"
TOPIC_ENTITIES_EXTRACTED = "entities.extracted"
TOPIC_GRAPH_UPDATES = "graph.updates"
TOPIC_QUERIES_LOG = "queries.log"

ALL_TOPICS = [
    TOPIC_RAW_DOCUMENTS,
    TOPIC_RAW_FEEDS,
    TOPIC_ENTITIES_EXTRACTED,
    TOPIC_GRAPH_UPDATES,
    TOPIC_QUERIES_LOG,
]

# Default topic config
DEFAULT_NUM_PARTITIONS = 3
DEFAULT_REPLICATION_FACTOR = 1


def get_admin_client() -> AdminClient:
    """Create a Kafka admin client."""
    return AdminClient({
        "bootstrap.servers": settings.kafka_bootstrap_servers,
    })


def create_topics(admin_client: AdminClient | None = None) -> None:
    """Create all required Kafka topics if they don't exist."""
    client = admin_client or get_admin_client()
    existing = set(client.list_topics(timeout=10).topics.keys())

    new_topics = []
    for topic_name in ALL_TOPICS:
        if topic_name not in existing:
            new_topics.append(
                NewTopic(
                    topic_name,
                    num_partitions=DEFAULT_NUM_PARTITIONS,
                    replication_factor=DEFAULT_REPLICATION_FACTOR,
                )
            )

    if not new_topics:
        logger.info("All Kafka topics already exist")
        return

    futures = client.create_topics(new_topics)
    for topic, future in futures.items():
        try:
            future.result()
            logger.info("Created topic: %s", topic)
        except Exception as e:
            logger.error("Failed to create topic %s: %s", topic, e)
