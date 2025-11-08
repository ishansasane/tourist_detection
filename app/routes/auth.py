from datetime import datetime, timedelta, timezone
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.databases.connection import get_db
from app.schemas.user import UserCreate, UserOut, RoleLiteral
from app.schemas.auth import TokenPair, LoginIn, PasswordResetRequest, PasswordResetConfirm
from app.models.user import User, RoleEnum
from app.models.password_reset import PasswordResetToken
from app.utils.security import (
    hash_password, verify_password,
    create_access_token, decode_token,
    blacklist_token, purge_expired_blacklisted,
)

router = APIRouter(prefix="/auth", tags=["Auth"])

def to_role_enum(role: RoleLiteral) -> RoleEnum:
    mapping = {
        "tourist": RoleEnum.tourist,
        "business_owner": RoleEnum.business_owner,
        "admin": RoleEnum.admin,
    }
    return mapping[role]

@router.post("/register", response_model=UserOut, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)):
    exists = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        role=to_role_enum(payload.role),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=TokenPair)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    pair = create_access_token(subject=user.email, role=user.role)
    # return only access token (simple app)
    return {"access_token": pair["token"]}

@router.post("/logout", status_code=204)
def logout(token: str, db: Session = Depends(get_db)):
    """
    Accepts the current access token (as raw string body or form field `token`).
    Blacklists it until its normal expiry. Client should also delete it locally.
    """
    try:
        payload = decode_token(token)
        jti = payload.get("jti")
        exp = payload.get("exp")
        if not jti or not exp:
            raise HTTPException(status_code=400, detail="Invalid token")
        expires_at = datetime.fromtimestamp(exp, tz=timezone.utc)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid token")

    blacklist_token(db, jti, expires_at)
    purge_expired_blacklisted(db)
    return

@router.post("/password-reset/request")
def request_password_reset(body: PasswordResetRequest, db: Session = Depends(get_db)):
    """
    Demo-friendly: returns the reset token in response (normally you'd email it).
    """
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    if not user:
        # do not reveal user existence; still respond OK
        return {"message": "If the email exists, a reset link has been generated."}

    token = str(uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    pr = PasswordResetToken(user_id=user.id, token=token, expires_at=expires_at)
    db.add(pr)
    db.commit()
    return {"message": "Password reset token created", "reset_token": token, "expires_at": expires_at.isoformat()}

@router.post("/password-reset/confirm")
def confirm_password_reset(body: PasswordResetConfirm, db: Session = Depends(get_db)):
    rec = db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token == body.token)
    ).scalar_one_or_none()

    if not rec or rec.used or rec.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Invalid or expired token")

    user = db.get(User, rec.user_id)
    if not user:
        raise HTTPException(status_code=400, detail="User not found")

    user.password_hash = hash_password(body.new_password)
    rec.used = True

    db.add_all([user, rec])
    db.commit()
    return {"message": "Password updated successfully"}
