# app/models/stats.py
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, func
from app.databases.connection import Base

class VisitStat(Base):
    __tablename__ = "visit_stats"
    id = Column(Integer, primary_key=True)
    place_id = Column(Integer, ForeignKey("places.id", ondelete="CASCADE"))
    timestamp = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    tourist_count = Column(Integer, nullable=False, default=0)
    density_level = Column(String, nullable=False, default="low")  # low/medium/high
