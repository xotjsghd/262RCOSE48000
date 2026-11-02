"""Password hashing and expiring, signed bearer tokens."""

from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from mathtoon_backend.config import Settings

passwords = PasswordHash.recommended()
# Verify unknown usernames too, avoiding a cheap username-existence timing signal.
DUMMY_HASH = passwords.hash("unused-login-timing-value")


def issue_token(user_id: str, settings: Settings) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": user_id,
            "iat": now,
            "exp": now + timedelta(minutes=settings.token_minutes),
            "iss": "mathtoon",
            "aud": "mathtoon-api",
        },
        settings.auth_secret,
        algorithm="HS256",
    )


def decode_token(token: str, settings: Settings) -> str:
    claims = jwt.decode(
        token,
        settings.auth_secret,
        algorithms=["HS256"],
        issuer="mathtoon",
        audience="mathtoon-api",
        options={"require": ["sub", "iat", "exp", "iss", "aud"]},
    )
    return claims["sub"]
