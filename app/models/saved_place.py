# app/models/saved_place.py
from sqlalchemy import Column, Integer, ForeignKey, UniqueConstraint
from app.databases.connection import Base

class SavedPlace(Base):
    __tablename__ = "saved_places"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    place_id = Column(Integer, ForeignKey("places.id", ondelete="CASCADE"))

    __table_args__ = (UniqueConstraint("user_id","place_id", name="uq_saved"),)
