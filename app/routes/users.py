from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.databases.connection import get_db
from app.schemas.user import UserOut
from app.models.user import User, RoleEnum
from app.utils.security import get_current_user, require_roles

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/me", response_model=UserOut)
def me(current: User = Depends(get_current_user)):
    return current

@router.get("/admin/secret")
def admin_only(_: User = Depends(require_roles(RoleEnum.admin))):
    return {"message": "Welcome, admin!"}

@router.get("/business/secret")
def business_only(_: User = Depends(require_roles(RoleEnum.business_owner, RoleEnum.admin))):
    return {"message": "Welcome, business owner (or admin)!"}
