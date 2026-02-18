"""Artemis Hunter — OSINT Intelligence Analysis Platform."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.api.routes import ingest, graph, query, audit
from backend.api.middleware import AuditMiddleware
from backend.audit.logger import AuditLogger
from backend.graph.client import KuzuClient

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger.info("Starting Artemis Hunter")

    # Initialize Kuzu graph database
    kuzu_client = KuzuClient(settings.kuzu_db_path)
    kuzu_client.initialize_schema()
    app.state.kuzu = kuzu_client

    # Initialize audit logger
    audit_logger = AuditLogger(settings.sqlite_db_path)
    audit_logger.initialize()
    app.state.audit = audit_logger

    yield

    logger.info("Shutting down Artemis Hunter")
    kuzu_client.close()


app = FastAPI(
    title="Artemis Hunter",
    description="OSINT Intelligence Analysis Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(AuditMiddleware)

app.include_router(ingest.router, prefix="/ingest", tags=["ingest"])
app.include_router(graph.router, prefix="/graph", tags=["graph"])
app.include_router(query.router, prefix="/query", tags=["query"])
app.include_router(audit.router, prefix="/audit", tags=["audit"])


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "artemis-hunter"}
