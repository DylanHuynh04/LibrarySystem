"""
Isolated Read-Only Database Adapter for the PoLP AI Reading Assistant.

Security model (Principle of Least Privilege):
- Production (PostgreSQL): connect via `AI_READONLY_DATABASE_URL` using `ai_readonly_role`
  (SELECT granted ONLY on v_public_books_catalog, v_public_branches, v_public_policies, public_knowledge_chunks).
- Local Dev / Test (SQLite): opens an independent connection with `PRAGMA query_only=ON`
  plus a C-level `sqlite3.Connection.set_authorizer` callback that HARD-DENIES:
  - any write/DDL statement (INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH, etc.)
  - any direct read on private tables (`users`, `fines`, `loans`, `reservations`, `audit_logs`, `refresh_tokens`, etc.)
  - allows reads ONLY on approved public views & `public_knowledge_chunks`.
"""
import sqlite3
from typing import Any, Dict, List

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine

from backend.src.bootstrap.config import AI_READONLY_DATABASE_URL

ALLOWED_PUBLIC_OBJECTS = frozenset(
    {
        "v_public_books_catalog",
        "v_public_branches",
        "v_public_policies",
        "public_knowledge_chunks",
    }
)

# SQLite authorizer action codes allowed for the PoLP read-only connection
_ALLOWED_ACTIONS = frozenset(
    {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
    }
)


def _sqlite_polp_authorizer(action: int, arg1: str | None, arg2: str | None, _dbname: str | None, source: str | None) -> int:
    """Enforce read-only public-view-only access inside SQLite itself."""
    if action == sqlite3.SQLITE_SELECT or action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_OK

    if action == sqlite3.SQLITE_READ:
        table = (arg1 or "").lower()
        # Direct access to approved public views or public_knowledge_chunks
        if table in ALLOWED_PUBLIC_OBJECTS:
            return sqlite3.SQLITE_OK
        # Underlying table reads are permitted ONLY when evaluated through an approved public view
        if source and source.lower() in ALLOWED_PUBLIC_OBJECTS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    # Allow read-only query_only PRAGMA check during connection setup
    if action == sqlite3.SQLITE_PRAGMA and (arg1 or "").lower() == "query_only" and (arg2 or "").upper() in ("ON", "1", "TRUE"):
        return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY


def create_ai_readonly_engine(url: str = AI_READONLY_DATABASE_URL) -> Engine:
    """Create a dedicated least-privilege SQLAlchemy engine for the AI Reading Assistant."""
    is_sqlite = url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    ro_engine = create_engine(url, connect_args=connect_args, future=True)

    if is_sqlite:
        @event.listens_for(ro_engine, "connect")
        def _lock_sqlite_readonly(dbapi_connection, _connection_record):
            cur = dbapi_connection.cursor()
            cur.execute("PRAGMA query_only=ON")
            cur.close()
            dbapi_connection.set_authorizer(_sqlite_polp_authorizer)

    return ro_engine


class AIReadOnlyRepository:
    """Public-only read adapter used exclusively by the AI Reading Assistant."""

    def __init__(self, ro_engine: Engine | None = None) -> None:
        self._engine = ro_engine

    def _get_engine(self) -> Engine:
        if self._engine is None:
            # Resolve lazily so test overrides of AI_READONLY_DATABASE_URL / DATABASE_URL apply cleanly
            import os
            from backend.src.bootstrap.config import AI_READONLY_DATABASE_URL as DEFAULT_RO_URL
            url = os.getenv("AI_READONLY_DATABASE_URL") or os.getenv("DATABASE_URL") or DEFAULT_RO_URL
            self._engine = create_ai_readonly_engine(url)
        return self._engine

    def dispose(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None

    def fetch_public_context(self) -> List[Dict[str, Any]]:
        """Read ONLY public_knowledge_chunks and v_public_* views via the locked read-only connection."""
        context: List[Dict[str, Any]] = []
        with self._get_engine().connect() as conn:
            for row in conn.execute(
                text("SELECT source_id, title, content FROM public_knowledge_chunks")
            ).mappings():
                context.append(
                    {
                        "source_id": row["source_id"],
                        "title": row["title"],
                        "content": row["content"],
                    }
                )

            for row in conn.execute(
                text(
                    "SELECT id, title, author, category, isbn, available_copies, total_copies, summary "
                    "FROM v_public_books_catalog"
                )
            ).mappings():
                context.append(
                    {
                        "source_id": f"BOOK#{row['id']}",
                        "title": f"{row['title']} ({row['author']})",
                        "content": (
                            f"ISBN: {row['isbn']}. Category: {row['category'] or 'General'}. "
                            f"Available: {row['available_copies']}/{row['total_copies']} copies. "
                            f"{row['summary'] or ''}"
                        ),
                    }
                )

            for row in conn.execute(
                text("SELECT code, name, address, opening_hours, phone FROM v_public_branches")
            ).mappings():
                context.append(
                    {
                        "source_id": f"BRANCH#{row['code']}",
                        "title": f"{row['name']} ({row['code']})",
                        "content": f"Address: {row['address']}. Hours: {row['opening_hours']}. Phone: {row['phone']}.",
                    }
                )

            for row in conn.execute(
                text("SELECT key, value, description, description_en FROM v_public_policies")
            ).mappings():
                context.append(
                    {
                        "source_id": f"POLICY#{row['key']}",
                        "title": f"Policy: {row['key']}",
                        "content": f"{row['description']} ({row['description_en'] or ''}) = {row['value']}",
                    }
                )

        return context


ai_readonly_repo = AIReadOnlyRepository()
