# app/models/feedback.py
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, func, Float, Text
from sqlalchemy.orm import relationship
from app.databases.connection import Base

class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    place_id = Column(Integer, ForeignKey("places.id", ondelete="CASCADE"))
    rating = Column(Float, nullable=False)  # 1..5
    comment = Column(Text, nullable=True)
    sentiment = Column(String, nullable=True)  # Happy/Neutral/Unhappy
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    place = relationship("Place", back_populates="feedbacks")
