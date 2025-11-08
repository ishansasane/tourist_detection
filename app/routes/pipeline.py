# app/routes/pipeline.py
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from typing import Optional
import numpy as np, cv2

from app.databases.connection import get_db
from app.models.place import Place
from app.models.stats import VisitStat
from app.ml.inference import run_yolo
from app.ml.postprocess import density_level_from_count
from app.utils.security import require_roles, RoleEnum, User

router = APIRouter(prefix="/pipeline", tags=["Pipelines"])


# ---------------------------------------------------------
# ✅ Image processing: YOLO → count → density → store
# ---------------------------------------------------------
@router.post("/image-process/{place_id}")
async def image_process(
    place_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin, RoleEnum.business_owner))
):
    # ✅ Ensure place exists
    place = db.get(Place, place_id)
    if not place:
        raise HTTPException(404, "Place not found")

    # ✅ Decode image
    data = await file.read()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(400, "Invalid image")

    # ✅ YOLO → REAL person count
    try:
        tourist_count = run_yolo(img)
    except Exception as e:
        raise HTTPException(500, f"YOLO failed: {str(e)}")

    # ✅ Compute density from count
    density = density_level_from_count(tourist_count, area_m2=100.0)

    # ✅ Save
    rec = VisitStat(
        place_id=place_id,
        tourist_count=tourist_count,
        density_level=density
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return {
        "place_id": place_id,
        "tourist_count": tourist_count,
        "density_level": density
    }


# ---------------------------------------------------------
# ✅ Text sentiment heuristic
# ---------------------------------------------------------
@router.post("/text-process")
def text_process(
    text: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    t = (text or "").lower()

    if any(k in t for k in ["love", "great", "good", "awesome", "amazing", "happy"]):
        s = "Happy"
    elif any(k in t for k in ["bad", "poor", "hate", "angry", "terrible", "sad"]):
        s = "Unhappy"
    else:
        s = "Neutral"

    return {"sentiment": s}


# ---------------------------------------------------------
# ✅ Batch job: recompute ratings + sentiment score
# ---------------------------------------------------------
@router.post("/batch/recompute")
def batch_recompute(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    from sqlalchemy import func
    from app.models.feedback import Feedback

    places = db.execute(select(Place)).scalars().all()

    for p in places:
        # Avg rating
        avg = db.execute(
            select(func.avg(Feedback.rating)).where(Feedback.place_id == p.id)
        ).scalar() or 0.0

        # Sentiment score
        rows = db.execute(
            select(Feedback.sentiment, func.count(Feedback.id))
            .where(Feedback.place_id == p.id)
            .group_by(Feedback.sentiment)
        ).all()

        total = sum(v for _, v in rows) or 1
        score = 0
        for k, v in rows:
            if k == "Happy":
                score += v
            elif k == "Unhappy":
                score -= v

        p.avg_rating = float(avg)
        p.sentiment_score = float(score / total)
        db.add(p)

    db.commit()
    return {"status": "ok", "updated": len(places)}
