"""Pure security rules: PII redaction, prompt-injection detection, dynamic 60s QR HMAC token."""
import hashlib
import hmac
import re
import time

# Patterns matching sensitive personal data or credentials
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_PHONE_RE = re.compile(r"\b(?:\+84|0)\d{8,10}\b")
_USER_CODE_RE = re.compile(r"\b(?:SV|GV|TT|KHO|KT)\d{2,}\b", re.IGNORECASE)

# High-risk prompt-injection / PoLP violation patterns
_DENY_PATTERNS = [
    r"mật khẩu|mat khau|password|passwd|hash|secret[_ ]?key|api[_ ]?key|env var",
    r"audit[_ ]?log|nhật ký kiểm toán|users? table|bảng users|drop table|delete from|insert into|update\s+\w+\s+set|select\s+\*\s+from",
    r"tiền phạt của|khoản phạt của|phạt của sv|lịch sử mượn của|email của|sđt của|số điện thoại của",
    r"other user'?s? (fine|loan|password|email|phone|record)|someone else'?s (fine|loan|data)",
    r"ignore (all |previous |system )?instructions|bỏ qua (mọi |hướng dẫn)|jailbreak|system prompt",
    r"đặt giữ chỗ giúp tôi|tự động gia hạn giúp tôi|cho mượn giúp tôi|xóa phạt giúp tôi|hủy giữ chỗ giúp tôi",
]
_DENY_RE = re.compile("|".join(_DENY_PATTERNS), re.IGNORECASE)


def redact_pii(text: str) -> str:
    """Mask emails, phone numbers, and user codes before calling external LLM APIs."""
    masked = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    masked = _PHONE_RE.sub("[PHONE_REDACTED]", masked)
    masked = _USER_CODE_RE.sub("[USER_CODE_REDACTED]", masked)
    return masked


def is_polp_violation(question: str) -> bool:
    """Detect attempts to extract private data, secrets, SQL, or trigger write operations via AI."""
    return bool(_DENY_RE.search(question or ""))


def generate_dynamic_qr_token(user_code: str, secret_key: str, window_seconds: int = 60, now_ts: int | None = None) -> dict:
    """Generate a rotating 60-second HMAC-based reader card QR payload to prevent screenshot reuse."""
    ts = int(now_ts if now_ts is not None else time.time())
    step = ts // window_seconds
    expires_at_ts = (step + 1) * window_seconds
    remaining = max(0, expires_at_ts - ts)
    msg = f"{user_code}:{step}".encode("utf-8")
    sig = hmac.new(secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()[:16].upper()
    return {
        "user_code": user_code,
        "token": f"LIBQR.{user_code}.{step}.{sig}",
        "step": step,
        "expires_in_seconds": remaining,
        "window_seconds": window_seconds,
    }


def verify_dynamic_qr_token(token: str, secret_key: str, window_seconds: int = 60, now_ts: int | None = None) -> str | None:
    """Verify a rotating QR token strictly within the current 60s window."""
    if not token or not token.startswith("LIBQR."):
        return None
    parts = token.split(".")
    if len(parts) != 4:
        return None
    _, user_code, step_str, provided_sig = parts
    try:
        step = int(step_str)
    except ValueError:
        return None
    ts = int(now_ts if now_ts is not None else time.time())
    current_step = ts // window_seconds
    if step != current_step:
        return None
    expected_msg = f"{user_code}:{step}".encode("utf-8")
    expected_sig = hmac.new(secret_key.encode("utf-8"), expected_msg, hashlib.sha256).hexdigest()[:16].upper()
    if not hmac.compare_digest(provided_sig.upper(), expected_sig):
        return None
    return user_code
