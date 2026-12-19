"""Authentication adapters: Local PBKDF2/HMAC + OAuth2/OIDC PKCE skeleton."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

from backend.src.bootstrap.config import (
    ACCESS_TOKEN_TTL_SECONDS,
    AUTH_MODE,
    OIDC_ALLOWED_DOMAIN,
    OIDC_CLIENT_ID,
    OIDC_ISSUER,
    OIDC_REDIRECT_URI,
    REFRESH_TOKEN_TTL_SECONDS,
    SECRET_KEY,
)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("utf-8")


def _b64url_decode(val: str) -> bytes:
    padding = "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode((val + padding).encode("utf-8"))


class LocalAndOIDCAuthAdapter:
    """Dual-mode auth adapter supporting Local university accounts & OAuth2/OIDC PKCE."""

    def hash_password(self, plain_password: str, salt: Optional[str] = None) -> str:
        if salt is None:
            salt = os.urandom(16).hex()
        dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return f"{salt}${dk.hex()}"

    def verify_password(self, plain_password: str, stored_hash: str) -> bool:
        if "$" not in stored_hash:
            return False
        salt, expected = stored_hash.split("$", 1)
        actual = self.hash_password(plain_password, salt).split("$", 1)[1]
        return hmac.compare_digest(actual, expected)

    def create_access_token(self, user_code: str, role: str, branch_code: Optional[str]) -> str:
        now = int(time.time())
        header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
        payload = _b64url_encode(
            json.dumps(
                {
                    "sub": user_code,
                    "role": role,
                    "branch_code": branch_code,
                    "iat": now,
                    "exp": now + ACCESS_TOKEN_TTL_SECONDS,
                    "jti": secrets.token_hex(8),
                },
                separators=(",", ":"),
            ).encode("utf-8")
        )
        signing_input = f"{header}.{payload}".encode("utf-8")
        sig = _b64url_encode(hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest())
        return f"{header}.{payload}.{sig}"

    def verify_access_token(self, token: str) -> Optional[Dict[str, Any]]:
        if not token or token.count(".") != 2:
            return None
        header, payload, sig = token.split(".")
        signing_input = f"{header}.{payload}".encode("utf-8")
        expected = _b64url_encode(hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        try:
            data = json.loads(_b64url_decode(payload).decode("utf-8"))
            if int(data.get("exp", 0)) < int(time.time()):
                return None
            return data
        except Exception:
            return None

    def create_refresh_token(self, user_code: str) -> tuple[str, str, int]:
        jti = secrets.token_hex(16)
        raw_token = f"{jti}.{secrets.token_urlsafe(32)}"
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        return raw_token, token_hash, REFRESH_TOKEN_TTL_SECONDS

    def hash_refresh_token(self, raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    def build_oidc_authorize_url(self, state: str, nonce: str, code_challenge: str) -> Dict[str, Any]:
        configured = bool(OIDC_ISSUER and OIDC_CLIENT_ID)
        if not configured:
            return {
                "configured": False,
                "auth_mode": AUTH_MODE,
                "allowed_domain": OIDC_ALLOWED_DOMAIN,
                "authorize_url": None,
                "message": "OIDC_ISSUER/OIDC_CLIENT_ID not configured; using AUTH_MODE=local for development.",
            }
        params = urlencode(
            {
                "client_id": OIDC_CLIENT_ID,
                "response_type": "code",
                "redirect_uri": OIDC_REDIRECT_URI,
                "scope": "openid profile email",
                "state": state,
                "nonce": nonce,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        return {
            "configured": True,
            "auth_mode": AUTH_MODE,
            "allowed_domain": OIDC_ALLOWED_DOMAIN,
            "authorize_url": f"{OIDC_ISSUER.rstrip('/')}/oauth2/v2.0/authorize?{params}",
            "message": "Ready for Microsoft Entra ID / Google OIDC PKCE login.",
        }
