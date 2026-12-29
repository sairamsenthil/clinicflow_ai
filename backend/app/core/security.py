
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import settings


password_hasher = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Hash a password using the recommended Argon2 configuration."""
    return password_hasher.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    """Verify a plain password against its stored hash."""
    return password_hasher.verify(
        plain_password,
        hashed_password,
    )


def create_access_token(
    user_id: UUID,
) -> str:
    """Create a signed JWT access token."""

    now = datetime.now(timezone.utc)

    # expires_at = now + timedelta(
    #     minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
    # )

    payload = {
        "sub": str(user_id),
        "iss": settings.JWT_ISSUER,
        "iat": now,
        # "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
