# app/models/place.py
from sqlalchemy import Column, Integer, String, Float, DateTime, func, Text
from sqlalchemy.orm import relationship
from app.databases.connection import Base

class Place(Base):
    __tablename__ = "places"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, index=True)
    location = Column(String, nullable=False, index=True)  # e.g., "Gateway of India, Mumbai"
    tags = Column(String, nullable=True)                   # comma-separated
    description = Column(Text, nullable=True)
    avg_rating = Column(Float, default=0.0)
    sentiment_score = Column(Float, default=0.0)           # -1..+1
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    feedbacks = relationship("Feedback", back_populates="place")
