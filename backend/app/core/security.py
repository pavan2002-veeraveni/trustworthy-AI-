"""Password hashing (scrypt), HS256 JWT helpers, and RBAC permission definitions."""
import base64
import hashlib
import hmac
import json
import secrets
import time

from app.core.errors import Unauthorized

VALID_ROLES = ("admin", "developer", "end-user")

ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "admin": (
        "dashboard:read",
        "documents:read",
        "documents:write",
        "documents:delete",
        "retrieval:search",
        "generation:create",
        "generation:any_audience",
        "generation:read_all",
        "validation:run",
        "repairs:read",
        "traces:read",
        "evaluation:read",
        "evaluation:run",
        "evaluation:label",
        "reports:read",
        "reports:export_all",
        "users:manage",
    ),
    "developer": (
        "dashboard:read",
        "documents:read",
        "documents:write",
        "retrieval:search",
        "generation:create",
        "generation:any_audience",
        "generation:read_all",
        "validation:run",
        "repairs:read",
        "traces:read",
        "evaluation:read",
        "evaluation:run",
        "reports:read",
        "reports:export_all",
    ),
    "end-user": (
        "dashboard:read",
        "documents:read",
        "retrieval:search",
        "generation:create",
        "reports:read",
    ),
}


def permissions_for(role: str) -> list[str]:
    return list(ROLE_PERMISSIONS.get(role, ()))


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, ())


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def hash_password(password: str) -> str:
    """Hash a password with stdlib scrypt and a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${_b64u_encode(salt)}${_b64u_encode(derived)}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Constant-time verification against a stored scrypt hash."""
    if not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = _b64u_decode(parts[1])
        expected = _b64u_decode(parts[2])
    except Exception:
        return False
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=len(expected))
    return hmac.compare_digest(derived, expected)


def create_access_token(user_id: str, username: str, role: str, secret: str, expire_minutes: int) -> str:
    """Create a compact HS256 JWT token."""
    now = int(time.time())
    header = _b64u_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64u_encode(json.dumps({
        "sub": user_id,
        "username": username,
        "role": role,
        "iat": now,
        "exp": now + expire_minutes * 60,
    }, separators=(",", ":")).encode())
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64u_encode(sig)}"


def decode_access_token(token: str, secret: str) -> dict:
    """Verify signature and expiration of an HS256 JWT token."""
    parts = token.split(".")
    if len(parts) != 3:
        raise Unauthorized("Invalid authentication token")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64u_decode(sig_b64)
    except Exception as exc:
        raise Unauthorized("Invalid authentication token") from exc
    if not hmac.compare_digest(actual_sig, expected_sig):
        raise Unauthorized("Invalid authentication token")
    try:
        payload = json.loads(_b64u_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise Unauthorized("Invalid authentication token") from exc
    if not isinstance(payload, dict) or "sub" not in payload or "exp" not in payload:
        raise Unauthorized("Invalid authentication token")
    if int(payload["exp"]) < int(time.time()):
        raise Unauthorized("Authentication token has expired")
    return payload
