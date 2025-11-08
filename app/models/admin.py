# app/models/admin.py
from sqlalchemy import Column, Integer, Float
from app.databases.connection import Base

class AdminThresholds(Base):
    __tablename__ = "admin_thresholds"
    id = Column(Integer, primary_key=True)  # singleton: id = 1
    crowd_alert_threshold = Column(Integer, default=50)   # people/100m^2
    satisfaction_drop_threshold = Column(Float, default=-0.4)  # delta in sentiment score
