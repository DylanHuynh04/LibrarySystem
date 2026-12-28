"""Read-only SQL Views enforcing Principle of Least Privilege (PoLP) for AI Reading Assistant."""
from sqlalchemy import text
from sqlalchemy.engine import Engine

PUBLIC_VIEWS_SQL = [
    """
    CREATE VIEW IF NOT EXISTS v_public_books_catalog AS
    SELECT
        b.id,
        b.isbn,
        b.title,
        b.author,
        b.publisher,
        b.publish_year,
        b.category,
        b.summary,
        SUM(CASE WHEN c.status = 'AVAILABLE' THEN 1 ELSE 0 END) AS available_copies,
        COUNT(c.id) AS total_copies
    FROM books b
    LEFT JOIN copies c ON c.book_id = b.id
    GROUP BY b.id, b.isbn, b.title, b.author, b.publisher, b.publish_year, b.category, b.summary
    """,
    """
    CREATE VIEW IF NOT EXISTS v_public_branches AS
    SELECT code, name, area, address, phone, opening_hours, closed_weekday
    FROM branches
    """,
    """
    CREATE VIEW IF NOT EXISTS v_public_policies AS
    SELECT key, value, description, description_en
    FROM policies
    """,
]

# Reference PostgreSQL least-privilege role DDL for Azure Database for PostgreSQL deployment
POSTGRES_AI_READONLY_DDL = """
-- Production Azure PostgreSQL PoLP setup (run once as DB admin):
CREATE ROLE ai_readonly_role NOINHERIT LOGIN PASSWORD '<from-key-vault>';
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ai_readonly_role;
GRANT SELECT ON v_public_books_catalog, v_public_branches, v_public_policies, public_knowledge_chunks TO ai_readonly_role;
"""


def ensure_public_views(engine: Engine) -> None:
    """Create read-only public views if supported by the current dialect (SQLite / PostgreSQL)."""
    is_postgres = engine.dialect.name == "postgresql"
    with engine.begin() as conn:
        for ddl in PUBLIC_VIEWS_SQL:
            sql = ddl.replace("CREATE VIEW IF NOT EXISTS", "CREATE OR REPLACE VIEW") if is_postgres else ddl
            conn.execute(text(sql))
