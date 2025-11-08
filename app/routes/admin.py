# app/routes/admin.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from typing import List

from app.databases.connection import get_db
from app.models.user import User, RoleEnum
from app.models.stats import VisitStat
from app.models.admin import AdminThresholds
from app.models.place import Place
from app.schemas.place import PlaceIn, PlaceOut
from app.utils.security import require_roles
from app.schemas.admin import ThresholdsIn, ThresholdsOut

router = APIRouter(prefix="/admin", tags=["Admin"])

# ======================= PLACE MANAGEMENT =======================

# ✅ Create a new place
@router.post("/place", response_model=PlaceOut)
def create_place(
    payload: PlaceIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    new_place = Place(
        name=payload.name,
        location=payload.location,
        tags=payload.tags,
        description=payload.description
    )
    db.add(new_place)
    db.commit()
    db.refresh(new_place)
    return new_place


# ✅ List all places
@router.get("/place", response_model=List[PlaceOut])
def list_places(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    return db.execute(select(Place)).scalars().all()


# ✅ Update place
@router.put("/place/{place_id}", response_model=PlaceOut)
def update_place(
    place_id: int,
    payload: PlaceIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    place = db.get(Place, place_id)
    if not place:
        raise HTTPException(404, "Place not found")

    place.name = payload.name
    place.location = payload.location
    place.tags = payload.tags
    place.description = payload.description

    db.add(place)
    db.commit()
    db.refresh(place)
    return place


# ✅ Delete place
@router.delete("/place/{place_id}", status_code=204)
def delete_place(
    place_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    place = db.get(Place, place_id)
    if not place:
        raise HTTPException(404, "Place not found")

    db.delete(place)
    db.commit()
    return


# ======================= DASHBOARD =======================

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.admin))):
    total_visits = db.execute(select(func.sum(VisitStat.tourist_count))).scalar() or 0
    crowded = db.execute(
        select(func.count(VisitStat.id)).where(VisitStat.density_level == "high")
    ).scalar() or 0
    return {"total_visitors": int(total_visits), "high_density_snapshots": int(crowded)}


# ======================= USER MANAGEMENT =======================

# User management (approve/ban users, roles)
@router.post("/users/{user_id}/ban", status_code=204)
def ban_user(user_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.admin))):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")

    # FUTURE: Add a `is_banned` column to User model
    raise HTTPException(501, "Add 'is_banned' bool to User model to support banning.")


@router.post("/users/{user_id}/role/{role}", status_code=204)
def set_role(user_id: int, role: str, db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.admin))):
    if role not in ("tourist", "business_owner", "admin"):
        raise HTTPException(400, "Invalid role")

    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")

    u.role = role
    db.add(u)
    db.commit()
    return


# ======================= THRESHOLDS =======================

@router.put("/thresholds", response_model=ThresholdsOut)
def set_thresholds(
    payload: ThresholdsIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(RoleEnum.admin))
):
    obj = db.get(AdminThresholds, 1)
    if not obj:
        obj = AdminThresholds(
            id=1,
            crowd_alert_threshold=payload.crowd_alert_threshold,
            satisfaction_drop_threshold=payload.satisfaction_drop_threshold
        )
    else:
        obj.crowd_alert_threshold = payload.crowd_alert_threshold
        obj.satisfaction_drop_threshold = payload.satisfaction_drop_threshold

    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


# ======================= HEATMAP =======================

@router.get("/heatmap")
def heatmap(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.admin))):
    rows = db.execute(
        select(VisitStat.place_id, func.sum(VisitStat.tourist_count)).group_by(VisitStat.place_id)
    ).all()
    return [{"place_id": pid, "total_visitors": int(total)} for pid, total in rows]
