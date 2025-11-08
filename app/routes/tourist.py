# app/routes/tourist.py
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, func, desc
from typing import List, Optional

from app.databases.connection import get_db
from app.models.user import User, RoleEnum
from app.models.place import Place
from app.models.feedback import Feedback
from app.models.saved_place import SavedPlace
from app.models.stats import VisitStat
from app.schemas.place import PlaceOut, PlaceSearchQuery
from app.schemas.feedback import FeedbackIn, FeedbackOut
from app.schemas.analytics import CrowdSnapshot, SatisfactionSummary
from app.utils.security import get_current_user, require_roles
from app.ml.inference import run_emotion, run_yolo
from app.ml.postprocess import density_level_from_count, sentiment_bucket
import numpy as np
import cv2

router = APIRouter(prefix="/tourist", tags=["Tourist"])

# Explore places (search, filters)
@router.get("/places", response_model=List[PlaceOut])
def explore_places(
    q: Optional[str] = Query(None),
    tag: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.tourist, RoleEnum.business_owner, RoleEnum.admin))
):
    stmt = select(Place)
    if q:
        stmt = stmt.where( (Place.name.ilike(f"%{q}%")) | (Place.location.ilike(f"%{q}%")) )
    if tag:
        stmt = stmt.where(Place.tags.ilike(f"%{tag}%"))
    stmt = stmt.order_by(desc(Place.avg_rating))
    return db.execute(stmt).scalars().all()

# View satisfaction ratings & sentiment summaries
@router.get("/places/{place_id}/satisfaction", response_model=SatisfactionSummary)
def place_satisfaction(place_id: int, db: Session = Depends(get_db)):
    place = db.get(Place, place_id)
    if not place:
        raise HTTPException(404, "Place not found")
    # average rating
    avg = db.execute(select(func.avg(Feedback.rating)).where(Feedback.place_id==place_id)).scalar() or 0.0
    # distribution by sentiment
    rows = db.execute(
        select(Feedback.sentiment, func.count(Feedback.id)).where(Feedback.place_id==place_id).group_by(Feedback.sentiment)
    ).all()
    dist = {k or "Unknown": int(v) for k,v in rows}
    return {"place_id": place_id, "avg_rating": float(avg), "sentiment_distribution": dist}

# See crowd density insights (latest snapshot)
@router.get("/places/{place_id}/crowd", response_model=List[CrowdSnapshot])
def place_crowd(place_id: int, db: Session = Depends(get_db)):
    rows = db.execute(
        select(VisitStat).where(VisitStat.place_id==place_id).order_by(desc(VisitStat.timestamp)).limit(10)
    ).scalars().all()
    return [
        {"place_id": r.place_id, "timestamp": r.timestamp.isoformat(), "tourist_count": r.tourist_count, "density_level": r.density_level}
        for r in rows
    ]

# Recommended places (simple: highest rating & recent positive sentiment)
@router.get("/places/recommendations", response_model=List[PlaceOut])
def recommendations(db: Session = Depends(get_db)):
    stmt = select(Place).order_by(desc(Place.avg_rating), desc(Place.sentiment_score)).limit(10)
    return db.execute(stmt).scalars().all()

# Trip planner & suggested best visiting times (naive: lowest density hours based on VisitStat)
@router.get("/trip/planner/{place_id}")
def trip_planner(place_id: int, db: Session = Depends(get_db)):
    # group by hour: avg tourist_count
    rows = db.execute(
        select(func.strftime("%H", VisitStat.timestamp), func.avg(VisitStat.tourist_count))
        .where(VisitStat.place_id==place_id)
        .group_by(func.strftime("%H", VisitStat.timestamp))
        .order_by(func.avg(VisitStat.tourist_count))
    ).all()
    best_hours = [int(h) for h,_ in rows[:3]] if rows else [9, 10, 11]
    return {"place_id": place_id, "suggested_hours_24h": best_hours}

# Submit feedback (rating + comment) -> derive sentiment via emotion keywords (simple heuristic)
@router.post("/feedback", response_model=FeedbackOut, status_code=201)
def submit_feedback(
    payload: FeedbackIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    fb = Feedback(
        user_id=user.id,
        place_id=payload.place_id,
        rating=payload.rating,
        comment=payload.comment or "",
        sentiment=None
    )
    # Simple heuristic on comment
    c = (payload.comment or "").lower()
    if any(k in c for k in ("love","great","good","awesome","amazing","happy")):
        fb.sentiment = "Happy"
    elif any(k in c for k in ("bad","poor","hate","angry","terrible","sad")):
        fb.sentiment = "Unhappy"
    else:
        fb.sentiment = "Neutral"

    db.add(fb)
    db.commit()
    db.refresh(fb)

    # update place aggregates (avg rating, sentiment score)
    avg = db.execute(select(func.avg(Feedback.rating)).where(Feedback.place_id==payload.place_id)).scalar() or 0.0
    sent_rows = db.execute(
        select(Feedback.sentiment, func.count(Feedback.id)).where(Feedback.place_id==payload.place_id).group_by(Feedback.sentiment)
    ).all()
    # score: Happy +1, Neutral 0, Unhappy -1 (normalized)
    total = sum(v for _,v in sent_rows) or 1
    score = 0
    for k,v in sent_rows:
        if k=="Happy": score += v
        elif k=="Unhappy": score -= v
    score = score / total

    place = db.get(Place, payload.place_id)
    if place:
        place.avg_rating = float(avg)
        place.sentiment_score = float(score)
        db.add(place)
        db.commit()

    return fb

# View own feedback history
@router.get("/feedback/me", response_model=List[FeedbackOut])
def my_feedback(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(select(Feedback).where(Feedback.user_id==user.id).order_by(Feedback.id.desc())).scalars().all()
    return rows

# Save places & preferences
@router.post("/saved/{place_id}", status_code=204)
def save_place(place_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not db.get(Place, place_id): raise HTTPException(404, "Place not found")
    db.add(SavedPlace(user_id=user.id, place_id=place_id))
    try:
        db.commit()
    except Exception:
        db.rollback()
    return

@router.get("/saved", response_model=List[PlaceOut])
def list_saved(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.execute(
        select(Place).join(SavedPlace, SavedPlace.place_id==Place.id).where(SavedPlace.user_id==user.id)
    ).scalars().all()
    return rows
