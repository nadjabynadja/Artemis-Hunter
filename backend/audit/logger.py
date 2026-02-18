"""SQLite-based audit logger for queries, ingestion, and API access."""

import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class AuditLogger:
    """Logs all significant operations to a SQLite database."""

    def __init__(self, db_path: str) -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._conn: sqlite3.Connection | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def initialize(self) -> None:
        """Create audit tables if they don't exist."""
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS query_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query_id TEXT NOT NULL,
                analyst_id TEXT NOT NULL,
                query_text TEXT NOT NULL,
                response_text TEXT,
                confidence TEXT,
                entities_referenced TEXT,
                documents_cited TEXT,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ingest_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id TEXT NOT NULL,
                source TEXT NOT NULL,
                title TEXT,
                status TEXT NOT NULL,
                error TEXT,
                timestamp TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS api_access_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                method TEXT NOT NULL,
                path TEXT NOT NULL,
                status_code INTEGER,
                analyst_id TEXT,
                timestamp TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_query_analyst ON query_log(analyst_id);
            CREATE INDEX IF NOT EXISTS idx_query_timestamp ON query_log(timestamp);
            CREATE INDEX IF NOT EXISTS idx_ingest_timestamp ON ingest_log(timestamp);
        """)
        self.conn.commit()
        logger.info("Audit tables initialized at %s", self.db_path)

    def log_query(self, query_id: str, analyst_id: str, query_text: str,
                  response_text: str = "", confidence: str = "",
                  entities_referenced: list[str] | None = None,
                  documents_cited: list[str] | None = None) -> None:
        """Log an analyst query and its response."""
        self.conn.execute(
            "INSERT INTO query_log "
            "(query_id, analyst_id, query_text, response_text, confidence, "
            "entities_referenced, documents_cited, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                query_id,
                analyst_id,
                query_text,
                response_text,
                confidence,
                json.dumps(entities_referenced or []),
                json.dumps(documents_cited or []),
                datetime.utcnow().isoformat(),
            ),
        )
        self.conn.commit()

    def log_ingest(self, document_id: str, source: str,
                   title: str = "", status: str = "success",
                   error: str = "") -> None:
        """Log a document ingestion event."""
        self.conn.execute(
            "INSERT INTO ingest_log "
            "(document_id, source, title, status, error, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (document_id, source, title, status, error,
             datetime.utcnow().isoformat()),
        )
        self.conn.commit()

    def log_api_access(self, method: str, path: str,
                       status_code: int, analyst_id: str = "") -> None:
        """Log an API access event."""
        self.conn.execute(
            "INSERT INTO api_access_log "
            "(method, path, status_code, analyst_id, timestamp) "
            "VALUES (?, ?, ?, ?, ?)",
            (method, path, status_code, analyst_id,
             datetime.utcnow().isoformat()),
        )
        self.conn.commit()

    def get_query_log(self, limit: int = 50,
                      analyst_id: str | None = None) -> list[dict[str, Any]]:
        """Retrieve query audit log entries."""
        if analyst_id:
            rows = self.conn.execute(
                "SELECT * FROM query_log WHERE analyst_id = ? "
                "ORDER BY timestamp DESC LIMIT ?",
                (analyst_id, limit),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM query_log ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_ingest_log(self, limit: int = 50) -> list[dict[str, Any]]:
        """Retrieve ingestion audit log entries."""
        rows = self.conn.execute(
            "SELECT * FROM ingest_log ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
