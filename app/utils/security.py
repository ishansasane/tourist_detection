# app/utils/security.py

import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, Iterable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from sqlalchemy import select, delete

from app.databases.connection import get_db
from app.models.user import User, RoleEnum
from app.models.token_blacklist import BlacklistedToken

# ====== Config ======
SECRET_KEY = os.environ.get("AUTH_SECRET_KEY", "CHANGE_ME_DEV_SECRET")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_EXPIRE_MINUTES", "60"))

# Argon2 (recommended: secure, no 72-byte limit)
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# Use HTTP Bearer so Swagger shows a single token field in Authorize dialog
http_bearer = HTTPBearer(auto_error=True)

# ====== Password utils ======
def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)

# ====== JWT utils ======
def create_access_token(
    *,
    subject: str,
    role: RoleEnum,
    expires_delta: Optional[timedelta] = None
) -> dict:
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    jti = str(uuid.uuid4())
    to_encode = {"sub": subject, "role": role.value, "exp": expire, "jti": jti}
    token = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return {"token": token, "exp": expire, "jti": jti}

def decode_token(token: str) -> dict:
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

# ====== Blacklist utils ======
async def is_token_blacklisted(db: Session, jti: str) -> bool:
    res = db.execute(select(BlacklistedToken).where(BlacklistedToken.jti == jti)).scalar_one_or_none()
    return res is not None

def blacklist_token(db: Session, jti: str, expires_at: datetime):
    obj = BlacklistedToken(jti=jti, expires_at=expires_at)
    db.add(obj)
    db.commit()

# Optional maintenance
def purge_expired_blacklisted(db: Session):
    now = datetime.now(timezone.utc)
    db.execute(delete(BlacklistedToken).where(BlacklistedToken.expires_at < now))
    db.commit()

# ====== Auth dependencies ======
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(http_bearer),
    db: Session = Depends(get_db),
) -> User:
    # Extract the raw JWT from "Authorization: Bearer <token>"
    token = credentials.credentials
    try:
        payload = decode_token(token)
        sub: str = payload.get("sub")
        role: str = payload.get("role")
        jti: str = payload.get("jti")
        if sub is None or role is None or jti is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    if await is_token_blacklisted(db, jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token revoked")

    user = db.execute(select(User).where(User.email == sub)).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user

def require_roles(*allowed: Iterable[RoleEnum]):
    allowed_values = {r.value if isinstance(r, RoleEnum) else r for r in allowed}

    def _check(user: User = Depends(get_current_user)) -> User:
        if user.role.value not in allowed_values:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return _check
