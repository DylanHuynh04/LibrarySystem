"""Hybrid Semantic Search (keyword + TF-IDF cosine + RRF) & PoLP Read-Only AI Reading Assistant."""
import math
import time
from collections import Counter
from typing import Any, Dict, List

from backend.src.domain.entities import (
    AssistantActionLink,
    AssistantCitation,
    AssistantReply,
)
from backend.src.domain.rules.security import is_polp_violation, redact_pii
from backend.src.domain.rules.text_norm import tokenize

# Simple bilingual intent expansion for semantic matching without external GPU/models
_SYNONYMS: Dict[str, List[str]] = {
    "ml": ["machine", "learning", "hoc", "may", "ai", "tri", "tue", "nhan", "tao", "python"],
    "ai": ["machine", "learning", "hoc", "may", "tri", "tue", "nhan", "tao", "du", "lieu"],
    "python": ["lap", "trinh", "python", "beginner", "co", "ban", "can", "ban", "du", "lieu"],
    "beginner": ["can", "ban", "co", "ban", "nhap", "mon", "nguoi", "moi"],
    "web": ["api", "fastapi", "react", "frontend", "backend", "thiet", "ke"],
    "database": ["csdl", "co", "so", "du", "lieu", "sql", "postgresql", "sqlite"],
    "algorithm": ["thuat", "toan", "cau", "truc", "du", "lieu", "dsa"],
    "java": ["lap", "trinh", "java", "huong", "doi", "tuong", "oop"],
    "architecture": ["kien", "truc", "phan", "mem", "software", "design", "hexagonal"],
    "security": ["bao", "mat", "an", "toan", "oauth", "oidc", "polp"],
    "fine": ["phat", "tre", "han", "diem", "ren", "luyen", "thi", "dua"],
    "renew": ["gia", "han", "muon", "them", "hoc", "ky"],
    "ebook": ["sach", "dien", "tu", "license", "pdf", "epub", "24h"],
}


def _expand_tokens(tokens: List[str]) -> List[str]:
    expanded = list(tokens)
    for tok in tokens:
        if tok in _SYNONYMS:
            expanded.extend(_SYNONYMS[tok])
        for key, vals in _SYNONYMS.items():
            if tok in vals and key not in expanded:
                expanded.append(key)
    return expanded


def _cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    common = set(a) & set(b)
    if not common:
        return 0.0
    num = sum(a[k] * b[k] for k in common)
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den else 0.0


class LocalHybridSearchAdapter:
    """Combines accentless token matching with synonym-expanded cosine similarity + RRF."""

    def score_semantic(self, query: str, documents: List[Dict[str, Any]]) -> List[tuple[int, float]]:
        q_tokens = _expand_tokens(tokenize(query))
        if not q_tokens:
            return [(doc["id"], 0.0) for doc in documents]
        q_vec = Counter(q_tokens)
        scored = []
        for doc in documents:
            doc_text = f"{doc.get('title', '')} {doc.get('author', '')} {doc.get('category', '')} {doc.get('summary', '')}"
            d_tokens = _expand_tokens(tokenize(doc_text))
            score = _cosine(q_vec, Counter(d_tokens))
            scored.append((doc["id"], round(score, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored


class PoLPReadOnlyAIAssistantAdapter:
    """
    Least-Privilege AI Reading Assistant (PoLP):
    - Receives ONLY public README/Help Guide, public policy summaries, and public catalog metadata.
    - Blocks PII extraction, password/secret/audit_log access, SQL injection, and write actions.
    - Always attaches explicit [Nguồn: ...] citations and suggested read-only UI navigation links.
    """

    def answer(
        self,
        question: str,
        lang: str,
        user_role: str,
        public_context: List[Dict[str, Any]],
    ) -> AssistantReply:
        t0 = time.perf_counter()
        is_en = lang.lower().startswith("en")
        clean_q = (question or "").strip()

        if is_polp_violation(clean_q):
            elapsed = int((time.perf_counter() - t0) * 1000)
            msg = (
                "I operate strictly under the Principle of Least Privilege (PoLP). I cannot access user accounts, "
                "passwords, secrets, audit logs, other readers' loans/fines, raw SQL, or perform write actions "
                "(such as reserving, renewing, or paying fines on your behalf). Please use the appropriate page directly."
                if is_en
                else "Tôi hoạt động theo nguyên tắc đặc quyền ít nhất (PoLP): chỉ đọc tài liệu hướng dẫn công khai "
                "(README/Help Guide), chính sách mượn công khai và danh mục sách công khai. Tôi KHÔNG được phép truy cập "
                "mật khẩu, khóa bí mật, nhật ký kiểm toán, khoản mượn/phạt của người khác, hay tự thực hiện thao tác ghi "
                "(đặt giữ chỗ, gia hạn, thu phạt). Bạn vui lòng thao tác trực tiếp trên màn hình tương ứng."
            )
            return AssistantReply(
                answer=msg,
                citations=[
                    AssistantCitation(
                        source_id="SECURITY#PoLP",
                        title="PoLP Security Boundary",
                        snippet="Read-only access to public README, policies, and catalog metadata only.",
                    )
                ],
                suggested_actions=[
                    AssistantActionLink("Mở Hướng dẫn (/help)", "Open Help Guide (/help)", "/help"),
                    AssistantActionLink("Xem Sách của tôi (/my-loans)", "View My Loans (/my-loans)", "/my-loans"),
                ],
                refused=True,
                model_used="polp-guard",
                latency_ms=elapsed,
                tokens_estimated=len(clean_q.split()) + 40,
            )

        redacted_q = redact_pii(clean_q)
        q_tokens = _expand_tokens(tokenize(redacted_q))
        q_vec = Counter(q_tokens)

        ranked: List[tuple[float, Dict[str, Any]]] = []
        for chunk in public_context:
            c_tokens = _expand_tokens(tokenize(f"{chunk.get('title', '')} {chunk.get('content', '')}"))
            score = _cosine(q_vec, Counter(c_tokens))
            if score > 0:
                ranked.append((score, chunk))
        ranked.sort(key=lambda x: x[0], reverse=True)
        top_chunks = [c for _, c in ranked[:4]]

        elapsed = int((time.perf_counter() - t0) * 1000)
        if not top_chunks:
            fallback = (
                "I could not find a matching answer in the public README, policy summaries, or catalog metadata. "
                "Try asking about borrowing rules (student/lecturer), fines, e-books Lab 2, branch hours, or book recommendations."
                if is_en
                else "Tôi chưa tìm thấy thông tin phù hợp trong README, chính sách công khai hoặc danh mục sách. "
                "Bạn có thể hỏi về quy định mượn (SV/GV), tiền phạt, e-book Lab 2, giờ mở cửa chi nhánh hoặc gợi ý sách."
            )
            return AssistantReply(
                answer=fallback,
                citations=[],
                suggested_actions=[
                    AssistantActionLink("Tra cứu sách (/catalog)", "Browse Catalog (/catalog)", "/catalog"),
                    AssistantActionLink("Kho E-book (/ebooks)", "E-book Library (/ebooks)", "/ebooks"),
                ],
                refused=False,
                model_used="polp-local-rag",
                latency_ms=elapsed,
                tokens_estimated=len(redacted_q.split()) + 30,
            )

        citations = [
            AssistantCitation(
                source_id=ch["source_id"],
                title=ch["title"],
                snippet=ch["content"][:220].strip(),
            )
            for ch in top_chunks
        ]

        bullets = []
        for idx, ch in enumerate(top_chunks, start=1):
            snippet = ch["content"].replace("\n", " ").strip()
            if len(snippet) > 260:
                snippet = snippet[:257] + "..."
            bullets.append(f"- **{ch['title']}**: {snippet} `[Nguồn: {ch['source_id']}]`")

        header = (
            "Based on the public LibrarySystem documentation and catalog (read-only PoLP scope):"
            if is_en
            else "Dựa trên tài liệu công khai (README, chính sách, danh mục sách) — phạm vi chỉ đọc PoLP:"
        )
        note = (
            "\n\n*AI-generated summary from public sources. Confirm actions directly in the app.*"
            if is_en
            else "\n\n*Nội dung do AI tổng hợp từ nguồn công khai. Mọi thao tác mượn/giữ chỗ/gia hạn cần bạn tự xác nhận trên giao diện.*"
        )
        answer_text = header + "\n" + "\n".join(bullets) + note

        actions: List[AssistantActionLink] = []
        lower_q = redacted_q.lower()
        if any(k in lower_q for k in ("ebook", "e-book", "điện tử", "license", "pdf")):
            actions.append(AssistantActionLink("Mở Kho E-book", "Open E-books", "/ebooks"))
        if any(k in lower_q for k in ("giữ", "reserve", "sách", "book", "tìm", "python", "java")):
            actions.append(AssistantActionLink("Tìm trong OPAC", "Search OPAC", "/catalog"))
        if any(k in lower_q for k in ("gia hạn", "renew", "phạt", "fine", "mượn", "loan")):
            actions.append(AssistantActionLink("Mở Phiếu mượn số", "Open My Loans", "/my-loans"))
        if any(k in lower_q for k in ("chi nhánh", "branch", "giờ", "hours", "địa chỉ")):
            actions.append(AssistantActionLink("Xem Bản đồ chi nhánh", "View Branches Map", "/branches"))
        if not actions:
            actions.append(AssistantActionLink("Mở Help Guide", "Open Help Guide", "/help"))

        return AssistantReply(
            answer=answer_text,
            citations=citations,
            suggested_actions=actions,
            refused=False,
            model_used="polp-local-rag",
            latency_ms=elapsed,
            tokens_estimated=len(redacted_q.split()) + sum(len(c["content"].split()) for c in top_chunks),
            metadata={"redacted_query": redacted_q, "user_role": user_role},
        )
