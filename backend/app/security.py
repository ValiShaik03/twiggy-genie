from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer
from pwdlib import PasswordHash

from .config import require_env
from .database import get_db

SECRET = require_env("JWT_SECRET")
if len(SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters")
ISSUER = "twiggy-genie"
AUDIENCE = "twiggy-api"
hasher = PasswordHash.recommended()
DUMMY_HASH = hasher.hash("unused-timing-protection-password")
bearer = HTTPBearer(auto_error=False)


def create_token(user_id: UUID) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(hours=24),
         "iss": ISSUER, "aud": AUDIENCE},
        SECRET, algorithm="HS256",
    )


def unauthorized():
    return HTTPException(401, "Invalid or expired credentials",
                         headers={"WWW-Authenticate": "Bearer"})


def decode_token(token: str) -> UUID:
    # The algorithm is fixed by the server, not chosen by the token.
    try:
        claims = jwt.decode(
            token, SECRET, algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE,
            options={"require": ["sub", "iat", "exp", "iss", "aud"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError):
        raise unauthorized()


def get_current_user(credentials=Depends(bearer), conn=Depends(get_db)):
    if credentials is None:
        raise unauthorized()
    user_id = decode_token(credentials.credentials)
    user = conn.execute(
        """SELECT id, email, city, address, diet, allergens, budget, delivery_lat, delivery_lng
           FROM twiggy.users WHERE id = %s""",
        (user_id,),
    ).fetchone()
    if user is None:
        raise unauthorized()
    return user
