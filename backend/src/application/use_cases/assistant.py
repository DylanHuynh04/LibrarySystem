"""PoLP Read-Only AI Reading Assistant use case (zero access to private tables)."""
from typing import Any, Dict

from sqlalchemy.orm import Session

from backend.src.adapters.outbound.persistence.ai_readonly import ai_readonly_repo
from backend.src.adapters.outbound.persistence.models import UserModel
from backend.src.application.use_cases.common import llm_adapter, log_audit, rate_limiter
from backend.src.bootstrap.config import AI_DAILY_QUOTA_PER_USER
from backend.src.domain.exceptions import DomainError


def ask_reading_assistant(db: Session, user: UserModel, question: str, lang: str = "vi") -> Dict[str, Any]:
    quota_key = f"ai_quota:{user.user_code}"
    if not rate_limiter.allow_quota(quota_key, AI_DAILY_QUOTA_PER_USER, 86400):
        raise DomainError(
            "AI_QUOTA_EXCEEDED",
            "Bạn đã đạt giới hạn câu hỏi AI trong ngày. Vui lòng thử lại vào ngày mai.",
            429,
            "Daily AI assistant question quota reached. Please try again tomorrow.",
        )

    # STRICT PoLP: fetch context ONLY via the isolated read-only connection
    # (`ai_readonly_role` in PostgreSQL; `PRAGMA query_only=ON` + SQLite authorizer in dev/test).
    public_context = ai_readonly_repo.fetch_public_context()
    reply = llm_adapter.answer(question=question, lang=lang, user_role=user.role, public_context=public_context)

    # Log anonymized metadata only (never sensitive raw prompt text)
    log_audit(
        db,
        actor_code=user.user_code,
        action="AI_ASSISTANT_QUERY",
        entity_type="AIAssistant",
        entity_id="polp-readonly",
        after_state={
            "user_role": user.role,
            "refused": reply.refused,
            "latency_ms": reply.latency_ms,
            "tokens_estimated": reply.tokens_estimated,
            "sources": [c.source_id for c in reply.citations],
        },
    )
    db.commit()
    return {
        "answer": reply.answer,
        "citations": [{"source_id": c.source_id, "title": c.title, "snippet": c.snippet} for c in reply.citations],
        "suggested_actions": [{"label_vi": a.label_vi, "label_en": a.label_en, "path": a.path} for a in reply.suggested_actions],
        "refused": reply.refused,
        "model_used": reply.model_used,
        "latency_ms": reply.latency_ms,
        "tokens_estimated": reply.tokens_estimated,
        "polp_scope": ["v_public_books_catalog", "v_public_branches", "v_public_policies", "public_knowledge_chunks"],
        "denied_tables": ["users", "loans", "fines", "reservations", "audit_logs", "refresh_tokens"],
    }
