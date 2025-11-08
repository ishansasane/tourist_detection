from sqlalchemy import Column, Integer, String, DateTime
from app.databases.connection import Base
from datetime import datetime

class BlacklistedToken(Base):
    __tablename__ = "blacklisted_tokens"

    id = Column(Integer, primary_key=True, index=True)
    jti = Column(String, unique=True, index=True, nullable=False)      # JWT ID
    expires_at = Column(DateTime, nullable=False)                      # when token would naturally expire
