"""Local object storage adapter (Azure Blob Storage replacement for dev) with signed expiring URLs."""
import base64
import hashlib
import hmac
import json
import time
from pathlib import Path
from typing import Any, Dict, Optional

from backend.src.bootstrap.config import EBOOK_STORAGE_DIR, SECRET_KEY


class LocalObjectStorageAdapter:
    """Stores e-book assets under a private directory and issues short-lived signed tokens."""

    def __init__(self, root_dir: Path = EBOOK_STORAGE_DIR) -> None:
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save_ebook_content(self, object_key: str, content: bytes) -> str:
        safe_key = object_key.replace("..", "").lstrip("/\\")
        target = self.root_dir / safe_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return safe_key

    def read_ebook_bytes(self, object_key: str) -> bytes:
        safe_key = object_key.replace("..", "").lstrip("/\\")
        target = self.root_dir / safe_key
        if not target.exists():
            return b"# E-book content unavailable\n"
        return target.read_bytes()

    def create_signed_read_url(self, object_key: str, user_code: str, ttl_minutes: int = 10) -> Dict[str, Any]:
        exp = int(time.time()) + ttl_minutes * 60
        payload_bytes = json.dumps(
            {"key": object_key, "sub": user_code, "exp": exp},
            separators=(",", ":"),
        ).encode("utf-8")
        payload = base64.urlsafe_b64encode(payload_bytes).decode("utf-8")
        sig = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        token = f"{payload}.{sig}"
        return {
            "signed_token": token,
            "reader_url": f"/api/v1/ebooks/stream?token={token}",
            "expires_at_epoch": exp,
            "ttl_minutes": ttl_minutes,
            "watermark": f"{user_code} · LibrarySystem · Licensed Digital Copy",
        }

    def verify_signed_token(self, token: str) -> Optional[Dict[str, Any]]:
        if not token or "." not in token:
            return None
        payload, sig = token.rsplit(".", 1)
        expected = hmac.new(SECRET_KEY.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        try:
            data = json.loads(base64.urlsafe_b64decode(payload.encode("utf-8")).decode("utf-8"))
            if int(data.get("exp", 0)) < int(time.time()):
                return None
            return data
        except Exception:
            return None
