# app/ml/postprocess.py
import numpy as np
from typing import Literal

DensityLevel = Literal["low","medium","high"]

def density_level_from_count(count: int, area_m2: float = 100.0) -> DensityLevel:
    # Simple rule: people per 100 m^2
    ppl_per_100 = count / max(area_m2, 1.0) * 100.0
    if ppl_per_100 < 10: return "low"
    if ppl_per_100 < 30: return "medium"
    return "high"

def sentiment_bucket(label: str) -> Literal["Happy","Neutral","Unhappy"]:
    label = label.lower()
    if label in ("happy","surprise"): return "Happy"
    if label in ("neutral",): return "Neutral"
    return "Unhappy"
