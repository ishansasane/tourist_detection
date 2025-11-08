# app/schemas/feedback.py
from pydantic import BaseModel
from typing import Optional

class FeedbackIn(BaseModel):
    place_id: int
    rating: float
    comment: Optional[str] = None

class FeedbackOut(BaseModel):
    id: int
    place_id: int
    rating: float
    comment: Optional[str]
    sentiment: Optional[str]

    class Config:
        from_attributes = True
