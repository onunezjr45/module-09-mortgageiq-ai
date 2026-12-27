"""Salted password hashing and signed, expiring JWTs."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError

ISSUER = "mortgageiq-local"

def signing_key(data_dir):
    """Persist a random signing key outside version control."""
    value = os.getenv("JWT_SECRET")
    if value:
        if len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return value
    path = data_dir / "jwt.key"
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    key = path.read_text().strip()
    if len(key) < 32:
        raise ValueError("Invalid stored signing key")
    return key

def hash_password(password):
    salt = secrets.token_bytes(16)
    result = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + result.hex()

def verify_password(password, stored):
    try:
        salt, expected = stored.split(":")
        result = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(result.hex(), expected)
    except (ValueError, TypeError):
        return False

def create_token(user_id, key):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iss": ISSUER, "iat": now,
                       "exp": now + timedelta(hours=2)}, key, algorithm="HS256")

def token_user(token, key):
    try:
        claims = jwt.decode(token, key, algorithms=["HS256"], issuer=ISSUER,
                            options={"require_exp": True, "require_sub": True, "require_iss": True})
        uid = int(claims["sub"])
        if uid <= 0:
            raise ValueError("Invalid user ID")
        return uid
    except (JWTError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("Invalid or expired token") from exc
