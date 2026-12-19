"""Outbound Port contracts (typing.Protocol) for Hexagonal Architecture."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Protocol

from backend.src.domain.entities import AssistantReply


class ClockPort(Protocol):
    """Time source port enabling deterministic tests with UTC+7."""
    def now(self) -> datetime: ...
    def today(self) -> date: ...


class RateLimiterPort(Protocol):
    """Login brute-force lockout & AI quota limiter port (InMemory / Redis)."""
    def is_locked(self, key: str, max_attempts: int, window_seconds: int) -> bool: ...
    def record_failure(self, key: str, window_seconds: int) -> None: ...
    def clear(self, key: str) -> None: ...
    def allow_quota(self, key: str, limit: int, window_seconds: int) -> bool: ...


class AuthProviderPort(Protocol):
    """Authentication provider port supporting Local Dev and OAuth2/OIDC SSO."""
    def build_oidc_authorize_url(self, state: str, nonce: str, code_challenge: str) -> Dict[str, Any]: ...
    def verify_password(self, plain_password: str, stored_hash: str) -> bool: ...
    def hash_password(self, plain_password: str) -> str: ...
    def create_access_token(self, user_code: str, role: str, branch_code: Optional[str]) -> str: ...
    def create_refresh_token(self, user_code: str) -> tuple[str, str, int]: ...
    def verify_access_token(self, token: str) -> Optional[Dict[str, Any]]: ...


class NotificationPort(Protocol):
    """Multi-channel notification delivery port (In-App, Email, SMS)."""
    def send(
        self,
        channel: str,
        recipient_code: str,
        title_vi: str,
        title_en: str,
        body_vi: str,
        body_en: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]: ...


class ObjectStoragePort(Protocol):
    """Digital resource storage port (Azure Blob / Local filesystem) with signed URLs."""
    def save_ebook_content(self, object_key: str, content: bytes) -> str: ...
    def create_signed_read_url(self, object_key: str, user_code: str, ttl_minutes: int = 10) -> Dict[str, Any]: ...
    def verify_signed_token(self, token: str) -> Optional[Dict[str, Any]]: ...
    def read_ebook_bytes(self, object_key: str) -> bytes: ...


class PartnerLibraryPort(Protocol):
    """External partner library adapter port (ĐH ABC) with circuit breaker protection."""
    def sync_licenses(self, partner_code: str, local_ebooks: List[Dict[str, Any]]) -> Dict[str, Any]: ...
    def can_borrow_from_partner(self, partner_code: str, partner_status: str) -> tuple[bool, str]: ...


class VectorSearchPort(Protocol):
    """Hybrid keyword + semantic vector search port (pgvector / Azure AI Search / Local TF-IDF)."""
    def score_semantic(self, query: str, documents: List[Dict[str, Any]]) -> List[tuple[int, float]]: ...


class LLMProviderPort(Protocol):
    """Scoped, read-only AI Reading Assistant port enforcing Principle of Least Privilege (PoLP)."""
    def answer(
        self,
        question: str,
        lang: str,
        user_role: str,
        public_context: List[Dict[str, Any]],
    ) -> AssistantReply: ...
