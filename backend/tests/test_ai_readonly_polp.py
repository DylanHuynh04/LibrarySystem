"""Database-level PoLP enforcement tests for the AI Reading Assistant read-only connection."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError, OperationalError

from backend.src.adapters.outbound.persistence.ai_readonly import (
    AIReadOnlyRepository,
    create_ai_readonly_engine,
)
from backend.src.bootstrap.config import DATABASE_URL


def test_ai_readonly_allows_public_views_and_knowledge_chunks():
    ro_engine = create_ai_readonly_engine(DATABASE_URL)
    try:
        repo = AIReadOnlyRepository(ro_engine)
        ctx = repo.fetch_public_context()
        source_ids = {item["source_id"] for item in ctx}
        assert any(sid.startswith("README#") for sid in source_ids)
        assert any(sid.startswith("BOOK#") for sid in source_ids)
        assert any(sid.startswith("BRANCH#") for sid in source_ids)
        assert any(sid.startswith("POLICY#") for sid in source_ids)
    finally:
        ro_engine.dispose()


@pytest.mark.parametrize(
    "forbidden_sql",
    [
        "SELECT * FROM users",
        "SELECT * FROM fines",
        "SELECT * FROM audit_logs",
        "SELECT * FROM loans",
        "SELECT * FROM reservations",
        "SELECT * FROM refresh_tokens",
        "DELETE FROM public_knowledge_chunks",
        "UPDATE policies SET value = '999'",
        "INSERT INTO public_knowledge_chunks (source_id, source_type, title, content, content_norm) VALUES ('X','Y','Z','A','a')",
    ],
)
def test_ai_readonly_denies_private_tables_and_writes(forbidden_sql):
    ro_engine = create_ai_readonly_engine(DATABASE_URL)
    try:
        with ro_engine.connect() as conn:
            with pytest.raises((DatabaseError, OperationalError)):
                conn.execute(text(forbidden_sql))
    finally:
        ro_engine.dispose()
