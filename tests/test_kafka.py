"""Tests for Kafka topic definitions and configuration."""

from backend.kafka.topics import (
    TOPIC_RAW_DOCUMENTS,
    TOPIC_RAW_FEEDS,
    TOPIC_ENTITIES_EXTRACTED,
    TOPIC_GRAPH_UPDATES,
    TOPIC_QUERIES_LOG,
    ALL_TOPICS,
)


class TestTopicDefinitions:
    def test_all_topics_defined(self):
        assert len(ALL_TOPICS) == 5

    def test_topic_names(self):
        assert TOPIC_RAW_DOCUMENTS == "raw.documents"
        assert TOPIC_RAW_FEEDS == "raw.feeds"
        assert TOPIC_ENTITIES_EXTRACTED == "entities.extracted"
        assert TOPIC_GRAPH_UPDATES == "graph.updates"
        assert TOPIC_QUERIES_LOG == "queries.log"

    def test_all_topics_list_contains_all(self):
        expected = {
            "raw.documents",
            "raw.feeds",
            "entities.extracted",
            "graph.updates",
            "queries.log",
        }
        assert set(ALL_TOPICS) == expected

    def test_topic_names_follow_convention(self):
        """All topic names should use dot notation."""
        for topic in ALL_TOPICS:
            assert "." in topic, f"Topic {topic} doesn't use dot notation"
