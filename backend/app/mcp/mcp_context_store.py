"""
Context variable store for passing per-request auth token (and optional DB override)
into official MCP SDK tool handlers. Uses contextvars for async task isolation.
"""
import contextvars
from typing import Any, Optional

# Holds the bearer token for the current MCP request
current_token: contextvars.ContextVar[str] = contextvars.ContextVar(
    "current_token", default=""
)

# Optional per-request SQLAlchemy Session (used when FastAPI overrides get_db in tests)
current_db: contextvars.ContextVar[Optional[Any]] = contextvars.ContextVar(
    "current_db", default=None
)
