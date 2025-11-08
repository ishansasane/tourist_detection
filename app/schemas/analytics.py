# app/schemas/analytics.py
from pydantic import BaseModel
from typing import List, Optional

class CrowdSnapshot(BaseModel):
    place_id: int
    timestamp: str
    tourist_count: int
    density_level: str

class SatisfactionSummary(BaseModel):
    place_id: int
    avg_rating: float
    sentiment_distribution: dict  # {"Happy": x, "Neutral": y, "Unhappy": z}
