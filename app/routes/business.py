# app/routes/business.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from typing import List
from app.databases.connection import get_db
from app.models.user import User, RoleEnum
from app.models.business import BusinessProfile
from app.models.place import Place
from app.models.feedback import Feedback
from app.models.stats import VisitStat
from app.utils.security import require_roles
import csv, io
from reportlab.pdfgen import canvas
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/owner", tags=["Business Owner"])

# Dashboard: visitor counts, peak hours (for owner’s place(s))
@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.business_owner, RoleEnum.admin))):
    # In a real app, link owner -> places via BusinessProfile
    places = db.execute(select(Place)).scalars().all()
    stats = {}
    for p in places:
        count = db.execute(select(func.sum(VisitStat.tourist_count)).where(VisitStat.place_id==p.id)).scalar() or 0
        peak_row = db.execute(
            select(func.strftime("%H", VisitStat.timestamp), func.avg(VisitStat.tourist_count))
            .where(VisitStat.place_id==p.id).group_by(func.strftime("%H", VisitStat.timestamp))
            .order_by(func.avg(VisitStat.tourist_count).desc())
        ).first()
        peak_hour = int(peak_row[0]) if peak_row else None
        stats[p.id] = {"place": p.name, "total_visitors": int(count), "peak_hour": peak_hour}
    return {"places": stats}

# Satisfaction & sentiment analytics for owner’s places
@router.get("/analytics")
def analytics(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.business_owner, RoleEnum.admin))):
    rows = db.execute(
        select(Place.id, Place.name, func.avg(Feedback.rating), func.count(Feedback.id))
        .join(Feedback, Feedback.place_id==Place.id, isouter=True)
        .group_by(Place.id)
    ).all()
    return [{"place_id": pid, "name": name, "avg_rating": float(avg or 0), "feedback_count": int(n or 0)} for pid,name,avg,n in rows]

# Export CSV report
@router.get("/reports.csv")
def export_csv(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.business_owner, RoleEnum.admin))):
    output = io.StringIO()
    w = csv.writer(output)
    w.writerow(["place_id","place","avg_rating","feedback_count"])
    rows = db.execute(
        select(Place.id, Place.name, func.avg(Feedback.rating), func.count(Feedback.id))
        .join(Feedback, Feedback.place_id==Place.id, isouter=True)
        .group_by(Place.id)
    ).all()
    for pid,name,avg,n in rows:
        w.writerow([pid, name, float(avg or 0), int(n or 0)])
    output.seek(0)
    return StreamingResponse(output, media_type="text/csv", headers={"Content-Disposition":"attachment; filename=owner_report.csv"})

# Export PDF report
@router.get("/reports.pdf")
def export_pdf(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.business_owner, RoleEnum.admin))):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setTitle("Owner Report")
    c.drawString(72, 800, "Owner Analytics Report")
    y = 770
    rows = db.execute(
        select(Place.name, func.avg(Feedback.rating), func.count(Feedback.id))
        .join(Feedback, Feedback.place_id==Place.id, isouter=True)
        .group_by(Place.id)
    ).all()
    for name,avg,n in rows:
        c.drawString(72, y, f"{name}: avg_rating={float(avg or 0):.2f}, feedbacks={int(n or 0)}")
        y -= 18
        if y < 72:
            c.showPage(); y = 800
    c.showPage()
    c.save()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf", headers={"Content-Disposition":"attachment; filename=owner_report.pdf"})
