#!/usr/bin/env bash
# Initialize Kafka topics for Artemis Hunter.
# Usage: ./scripts/init_kafka.sh [bootstrap_server]

set -euo pipefail

BOOTSTRAP="${1:-localhost:9092}"

TOPICS=(
    "raw.documents"
    "raw.feeds"
    "entities.extracted"
    "graph.updates"
    "queries.log"
)

echo "Waiting for Kafka to be ready at ${BOOTSTRAP}..."
for i in $(seq 1 30); do
    if kafka-topics --bootstrap-server "${BOOTSTRAP}" --list >/dev/null 2>&1; then
        echo "Kafka is ready."
        break
    fi
    echo "  Attempt ${i}/30..."
    sleep 2
done

for topic in "${TOPICS[@]}"; do
    echo "Creating topic: ${topic}"
    kafka-topics --bootstrap-server "${BOOTSTRAP}" \
        --create \
        --topic "${topic}" \
        --partitions 3 \
        --replication-factor 1 \
        --if-not-exists \
        2>/dev/null || echo "  Topic ${topic} may already exist"
done

echo "All topics created."
kafka-topics --bootstrap-server "${BOOTSTRAP}" --list
