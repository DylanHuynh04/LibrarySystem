"""Domain exceptions carrying stable i18n error_code identifiers."""
from typing import Any, Dict, Optional


class DomainError(Exception):
    """Framework-agnostic business rule violation with HTTP status hint and i18n error_code."""

    def __init__(
        self,
        error_code: str,
        message_vi: str,
        status_code: int = 400,
        message_en: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message_vi)
        self.error_code = error_code
        self.message_vi = message_vi
        self.message_en = message_en or message_vi
        self.status_code = status_code
        self.params = params or {}

    def localized_message(self, lang: str = "vi") -> str:
        return self.message_en if lang.lower().startswith("en") else self.message_vi
