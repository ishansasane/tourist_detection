# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.databases.connection import Base, engine
# import models so tables are created
from app.models.user import User
from app.models.password_reset import PasswordResetToken
from app.models.token_blacklist import BlacklistedToken
from app.models.place import Place
from app.models.feedback import Feedback
from app.models.saved_place import SavedPlace
from app.models.business import BusinessProfile
from app.models.stats import VisitStat
from app.models.admin import AdminThresholds

from app.routes.auth import router as auth_router
from app.routes.users import router as users_router
from app.routes.tourist import router as tourist_router
from app.routes.business import router as owner_router
from app.routes.admin import router as admin_router
from app.routes.pipeline import router as pipeline_router
from app.routes.export import router as export_router

app = FastAPI(title="Tourism Intelligence API (YOLO + Emotion + RBAC)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(tourist_router)
app.include_router(owner_router)
app.include_router(admin_router)
app.include_router(pipeline_router)
app.include_router(export_router)

@app.get("/")
def root():
    return {"message": "API up"}
