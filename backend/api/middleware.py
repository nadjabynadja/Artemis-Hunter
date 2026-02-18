"""FastAPI middleware for authentication and audit logging."""

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)


class AuditMiddleware(BaseHTTPMiddleware):
    """Logs all API requests to the audit logger."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start = time.time()
        response = await call_next(request)
        duration_ms = (time.time() - start) * 1000

        # Extract analyst_id from query params or headers
        analyst_id = (
            request.query_params.get("analyst_id", "")
            or request.headers.get("X-Analyst-ID", "")
        )

        # Log to audit system if available
        audit = getattr(request.app.state, "audit", None)
        if audit:
            audit.log_api_access(
                method=request.method,
                path=str(request.url.path),
                status_code=response.status_code,
                analyst_id=analyst_id,
            )

        logger.info(
            "%s %s -> %d (%.1fms) analyst=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            analyst_id or "anonymous",
        )
        return response
