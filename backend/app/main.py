"""FastAPI application: auth, prediction, history and PDF reports."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError

from .config import settings
from .explain import explain
from .inference import InvalidImageError, get_model
from .report import build_report
from .schemas import (HistoryItem, LoginIn, PatientIn, PredictionOut, RegisterIn, TokenOut, UserOut)
from .security import auth_limiter, create_token, current_user, hash_password, verify_password
from .storage import now, store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/jpg", "image/bmp", "image/webp", "application/octet-stream"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await store.init()
    get_model(settings.model_path)  # load once at start-up, fail fast if missing
    if not settings.jwt_secret_from_env:
        log.warning("JWT_SECRET not set - using a random secret; sessions end when the server restarts.")
    log.info("Ready: storage=%s model=%s", store.kind, settings.model_path.name)
    yield


app = FastAPI(title=settings.app_name, version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(InvalidImageError)
async def invalid_image(_: Request, exc: InvalidImageError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/")
async def root():
    return {"name": settings.app_name, "docs": "/docs", "health": "/health"}


@app.get("/health")
async def health():
    return {"status": "ok", "storage": store.kind, "database_ok": await store.ping()}


# ---------- auth ----------
@app.post("/auth/register", response_model=TokenOut, status_code=201, dependencies=[Depends(auth_limiter)])
async def register(body: RegisterIn):
    email = body.email.lower()
    created = await store.create_user({"name": body.name, "email": email,
                                       "password_hash": hash_password(body.password), "created_at": now()})
    if not created:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    return TokenOut(access_token=create_token(email), user=UserOut(name=body.name, email=email))


@app.post("/auth/login", response_model=TokenOut, dependencies=[Depends(auth_limiter)])
async def login(body: LoginIn):
    user = await store.get_user(body.email.lower())
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return TokenOut(access_token=create_token(user["email"]), user=UserOut(name=user["name"], email=user["email"]))


@app.get("/auth/me", response_model=UserOut)
async def me(user: dict = Depends(current_user)):
    return UserOut(name=user["name"], email=user["email"])


# ---------- prediction ----------
@app.post("/predict", response_model=PredictionOut)
async def predict(
    file: UploadFile = File(...),
    patient_name: str = Form(""),
    patient_id: str = Form(""),
    patient_age: str = Form(""),
    patient_gender: str = Form(""),
    user: dict = Depends(current_user),
):
    try:
        patient = PatientIn(patient_name=patient_name.strip(), patient_id=patient_id.strip(),
                            patient_age=int(patient_age) if patient_age.strip() else None,
                            patient_gender=patient_gender)
    except (ValidationError, ValueError):
        raise HTTPException(status_code=422, detail="Check the patient details (age 0-120, valid gender).")
    if file.content_type and file.content_type.lower() not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG, BMP or WEBP image.")
    limit = settings.max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)
    if not data:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"Image is larger than {settings.max_upload_mb} MB.")

    model = get_model(settings.model_path)
    result = await run_in_threadpool(model.predict, data)
    text, source = await explain(result.prediction, result.confidence, result.uncertain)
    record = {
        "owner": user["email"], "created_at": now(), "patient": patient.model_dump(),
        "prediction": result.prediction, "label": result.label, "confidence": result.confidence,
        "probabilities": result.probabilities, "uncertain": result.uncertain, "warnings": result.warnings,
        "explanation": text, "explanation_source": source,
        "original_jpeg": result.original_jpeg, "heatmap_jpeg": result.heatmap_jpeg,
    }
    pid = await store.add_prediction(record)
    return PredictionOut(id=pid, prediction=result.prediction, label=result.label, confidence=result.confidence,
                         probabilities=result.probabilities, uncertain=result.uncertain, explanation=text,
                         explanation_source=source, heatmap=result.heatmap_b64(), warnings=result.warnings,
                         patient=patient, created_at=record["created_at"])


@app.get("/predictions", response_model=list[HistoryItem])
async def history(limit: int = Query(20, ge=1, le=100), skip: int = Query(0, ge=0),
                  user: dict = Depends(current_user)):
    recs = await store.list_predictions(user["email"], limit, skip)
    return [HistoryItem(id=r["_id"], prediction=r["prediction"], label=r["label"], confidence=r["confidence"],
                        uncertain=r["uncertain"], patient=PatientIn(**r["patient"]), created_at=r["created_at"])
            for r in recs]


@app.delete("/predictions/{pid}", status_code=204)
async def delete_prediction(pid: str, user: dict = Depends(current_user)):
    if not await store.delete_prediction(pid, user["email"]):
        raise HTTPException(status_code=404, detail="Prediction not found.")
    return Response(status_code=204)


@app.get("/predictions/{pid}/report")
async def report(pid: str, user: dict = Depends(current_user)):
    rec = await store.get_prediction(pid, user["email"])
    if not rec:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    pdf = await run_in_threadpool(build_report, rec, user["name"])
    return Response(content=pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="mri-report-{pid[:8]}.pdf"'})
