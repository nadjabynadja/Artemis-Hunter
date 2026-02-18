"""Query API routes for Claude-powered intelligence analysis."""

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.reasoning.agent import AnalystAgent
from backend.reasoning.tools import GraphTools
from backend.kafka.producer import KafkaProducer
from backend.kafka.topics import TOPIC_QUERIES_LOG

logger = logging.getLogger(__name__)
router = APIRouter()


class QueryRequest(BaseModel):
    """Request body for submitting a natural language query."""
    question: str
    analyst_id: str


class QueryResponse(BaseModel):
    """Response from the Claude reasoning agent."""
    query_id: str
    answer: str
    reasoning_chain: list[str]
    entities_referenced: list[str]
    documents_cited: list[str]
    confidence: str


@router.post("", response_model=QueryResponse)
async def submit_query(request: Request, body: QueryRequest):
    """Submit a natural language query to the Claude reasoning agent.

    The analyst_id is required for attribution and audit logging.
    Every query and response is logged to SQLite and the queries.log
    Kafka topic.
    """
    if not body.analyst_id:
        raise HTTPException(
            status_code=400,
            detail="analyst_id is required for query attribution",
        )

    kuzu = request.app.state.kuzu
    audit = request.app.state.audit

    try:
        tools = GraphTools(kuzu)
        agent = AnalystAgent(graph_tools=tools)
        result = await agent.query(body.question, body.analyst_id)

        # Log to SQLite audit
        audit.log_query(
            query_id=result["query_id"],
            analyst_id=body.analyst_id,
            query_text=body.question,
            response_text=result["answer"],
            confidence=result["confidence"],
            entities_referenced=result["entities_referenced"],
            documents_cited=result["documents_cited"],
        )

        # Publish to queries.log Kafka topic
        try:
            producer = KafkaProducer()
            producer.produce(TOPIC_QUERIES_LOG, value=result)
            producer.flush()
        except Exception as e:
            logger.warning("Failed to publish query log to Kafka: %s", e)

        return QueryResponse(
            query_id=result["query_id"],
            answer=result["answer"],
            reasoning_chain=result["reasoning_chain"],
            entities_referenced=result["entities_referenced"],
            documents_cited=result["documents_cited"],
            confidence=result["confidence"],
        )

    except Exception as e:
        logger.error("Query failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
