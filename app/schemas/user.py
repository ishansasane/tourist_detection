from pydantic import BaseModel, EmailStr
from typing import Optional, Literal

RoleLiteral = Literal["tourist", "business_owner", "admin"]

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None
    role: RoleLiteral = "tourist"   # Tourist / Business Owner / Admin

class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: Optional[str] = None
    role: RoleLiteral

    class Config:
        from_attributes = True
