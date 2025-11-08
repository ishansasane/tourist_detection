# app/routes/export.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from fastapi.responses import StreamingResponse
import io, csv
from reportlab.pdfgen import canvas

from app.databases.connection import get_db
from app.models.stats import VisitStat
from app.models.place import Place
from app.utils.security import require_roles, RoleEnum, User

router = APIRouter(prefix="/export", tags=["Export"])

@router.get("/crowd.csv")
def crowd_csv(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.admin))):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["place_id","place","total_visitors"])
    rows = db.execute(
        select(Place.id, Place.name, func.sum(VisitStat.tourist_count))
        .join(VisitStat, VisitStat.place_id==Place.id)
        .group_by(Place.id, Place.name)
    ).all()
    for pid,name,total in rows:
        w.writerow([pid, name, int(total or 0)])
    out.seek(0)
    return StreamingResponse(out, media_type="text/csv",
        headers={"Content-Disposition":"attachment; filename=crowd_report.csv"})

@router.get("/satisfaction.pdf")
def satisfaction_pdf(db: Session = Depends(get_db), _: User = Depends(require_roles(RoleEnum.admin))):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setTitle("Satisfaction Report")
    c.drawString(72, 800, "System Satisfaction Report")
    y = 770
    from app.models.feedback import Feedback
    rows = db.execute(
        select(Place.name, func.avg(Feedback.rating), func.count(Feedback.id))
        .join(Feedback, Feedback.place_id==Place.id, isouter=True).group_by(Place.id)
    ).all()
    for name,avg,n in rows:
        c.drawString(72, y, f"{name}: avg={float(avg or 0):.2f}, n={int(n or 0)}")
        y -= 18
        if y < 72:
            c.showPage(); y = 800
    c.showPage(); c.save()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
        headers={"Content-Disposition":"attachment; filename=satisfaction_report.pdf"})
