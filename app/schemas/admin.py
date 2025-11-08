# app/schemas/admin.py
from pydantic import BaseModel

class ThresholdsIn(BaseModel):
    crowd_alert_threshold: int
    satisfaction_drop_threshold: float

class ThresholdsOut(ThresholdsIn):
    id: int
