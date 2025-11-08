# app/schemas/place.py
from pydantic import BaseModel
from typing import Optional, List

class PlaceIn(BaseModel):
    name: str
    location: str
    tags: Optional[str] = None
    description: Optional[str] = None

class PlaceOut(BaseModel):
    id: int
    name: str
    location: str
    tags: Optional[str]
    description: Optional[str]
    avg_rating: float
    sentiment_score: float

    class Config:
        from_attributes = True

class PlaceSearchQuery(BaseModel):
    q: Optional[str] = None
    tag: Optional[str] = None
